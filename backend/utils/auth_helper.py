"""
auth_helper.py
----------------
Job: give routes a single function -- get_current_company() -- that returns
the company making the current request, based on the JWT token attached to
it. This is the piece that makes multi-tenancy actually enforceable: every
route that touches company-owned data (jobs, candidates) calls this first,
then uses the returned company_id to filter every query and every insert.

Design decisions:
- We store company_id as the JWT's "identity" (the subject) and company_name
  as an additional custom claim. That means we can read company_name straight
  off the token without a second database lookup on every single request --
  cheap, and good enough since company_name changes rarely.
- get_current_company() re-reads live data from companies_collection ONLY
  for is_verified, since that's a field that can flip (email verification
  completing) during the lifetime of a token, and you don't want a stale
  token to keep reporting an old verification status. Everything else comes
  straight from the token's claims, which is fast and avoids an extra query
  on every request.
- This file assumes your login route (wherever that lives) creates tokens
  like this:
      access_token = create_access_token(
          identity=str(company["_id"]),
          additional_claims={"company_name": company["company_name"]},
      )
  If your login route encodes the token differently, get_current_company()
  below needs to match that shape exactly -- JWT claims are only useful if
  every route agrees on what's inside them.
"""

from flask_jwt_extended import get_jwt_identity, get_jwt
from bson import ObjectId
from utils.db import companies_collection


def get_current_company() -> dict:
    """
    Reads the JWT attached to the current request and returns the company
    making this request, as a dict:
        {"company_id": "...", "company_name": "...", "is_verified": bool}

    Must be called inside a route decorated with @jwt_required() -- calling
    this outside of a request with a valid token will raise, since there's
    no JWT context to read from.

    Raises:
        RuntimeError if the company_id in the token no longer matches any
        real company (e.g. the company was deleted after the token was issued).
    """
    company_id = get_jwt_identity()
    claims = get_jwt()

    company_name = claims.get("company_name")

    # Re-check is_verified live -- this is the one field worth a fresh read,
    # since it can change during a token's lifetime and stale tokens
    # shouldn't keep reporting outdated verification status.
    # company_id from the JWT is a string (JWT identities must be strings),
    # but MongoDB stores _id as an ObjectId. Without this conversion, the
    # query below compares a string against ObjectId-typed values and never
    # matches -- even though the company genuinely exists.
    company_record = companies_collection.find_one(
        {"_id": ObjectId(company_id)}, {"is_verified": 1}
    )
    if not company_record:
        raise RuntimeError(
            f"Token references company_id '{company_id}', but no matching "
            "company exists in the database."
        )

    return {
        "company_id": company_id,
        "company_name": company_name,
        "is_verified": company_record.get("is_verified", False),
    }