"""
checkpointer.py
---------------
MongoDB-backed LangGraph BaseCheckpointSaver so interrupted HITL workflows
persist across worker processes and server restarts (works with both Atlas and mongomock).
"""

import base64
from typing import Any, Iterator, Optional, Sequence, Tuple

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
)

from utils.db import db


class MongoCheckpointSaver(BaseCheckpointSaver):
    """Persists LangGraph checkpoints and pending writes in MongoDB."""

    def __init__(self) -> None:
        super().__init__()
        self.checkpoints = db["langgraph_checkpoints"]
        self.writes = db["langgraph_writes"]
        try:
            self.checkpoints.create_index([("thread_id", 1), ("checkpoint_ns", 1), ("checkpoint_id", 1)])
            self.writes.create_index([("thread_id", 1), ("checkpoint_ns", 1), ("checkpoint_id", 1)])
        except Exception:
            pass

    def _encode(self, obj: Any) -> tuple[str, str]:
        type_tag, raw = self.serde.dumps_typed(obj)
        return type_tag, base64.b64encode(raw).decode("ascii")

    def _decode(self, type_tag: str, b64: str) -> Any:
        return self.serde.loads_typed((type_tag, base64.b64decode(b64.encode("ascii"))))

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = get_checkpoint_id(config)

        query: dict[str, Any] = {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns}
        if checkpoint_id:
            query["checkpoint_id"] = checkpoint_id
            doc = self.checkpoints.find_one(query)
        else:
            doc = self.checkpoints.find_one(query, sort=[("checkpoint_id", -1)])

        if not doc:
            return None

        cp_id = doc["checkpoint_id"]
        checkpoint = self._decode(doc["checkpoint_type"], doc["checkpoint_b64"])
        metadata = self._decode(doc["metadata_type"], doc["metadata_b64"])
        parent_id = doc.get("parent_checkpoint_id")

        write_docs = list(
            self.writes.find({"thread_id": thread_id, "checkpoint_ns": checkpoint_ns, "checkpoint_id": cp_id})
            .sort("idx", 1)
        )
        pending_writes = [
            (w["task_id"], w["channel"], self._decode(w["val_type"], w["val_b64"]))
            for w in write_docs
        ]

        return CheckpointTuple(
            config={"configurable": {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns, "checkpoint_id": cp_id}},
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=(
                {"configurable": {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns, "checkpoint_id": parent_id}}
                if parent_id
                else None
            ),
            pending_writes=pending_writes,
        )

    def list(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> Iterator[CheckpointTuple]:
        query: dict[str, Any] = {}
        if config:
            query["thread_id"] = config["configurable"]["thread_id"]
            if "checkpoint_ns" in config["configurable"]:
                query["checkpoint_ns"] = config["configurable"]["checkpoint_ns"]
        if before:
            bid = get_checkpoint_id(before)
            if bid:
                query["checkpoint_id"] = {"$lt": bid}

        cursor = self.checkpoints.find(query).sort("checkpoint_id", -1)
        if limit:
            cursor = cursor.limit(limit)

        for doc in cursor:
            yield CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": doc["thread_id"],
                        "checkpoint_ns": doc["checkpoint_ns"],
                        "checkpoint_id": doc["checkpoint_id"],
                    }
                },
                checkpoint=self._decode(doc["checkpoint_type"], doc["checkpoint_b64"]),
                metadata=self._decode(doc["metadata_type"], doc["metadata_b64"]),
                parent_config=None,
                pending_writes=[],
            )

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = checkpoint["id"]
        parent_id = config["configurable"].get("checkpoint_id")

        cp_type, cp_b64 = self._encode(checkpoint)
        md_type, md_b64 = self._encode(metadata)

        self.checkpoints.update_one(
            {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns, "checkpoint_id": checkpoint_id},
            {"$set": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
                "parent_checkpoint_id": parent_id,
                "checkpoint_type": cp_type,
                "checkpoint_b64": cp_b64,
                "metadata_type": md_type,
                "metadata_b64": md_b64,
            }},
            upsert=True,
        )
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[Tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = config["configurable"]["checkpoint_id"]
        for idx, (channel, value) in enumerate(writes):
            v_type, v_b64 = self._encode(value)
            self.writes.update_one(
                {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": checkpoint_id,
                    "task_id": task_id,
                    "idx": idx,
                },
                {"$set": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": checkpoint_id,
                    "task_id": task_id,
                    "idx": idx,
                    "channel": channel,
                    "val_type": v_type,
                    "val_b64": v_b64,
                }},
                upsert=True,
            )
