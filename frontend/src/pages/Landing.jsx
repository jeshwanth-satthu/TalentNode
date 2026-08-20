import Navbar from '../components/landing/Navbar';
import Hero from '../components/landing/Hero';

export default function Landing() {
  return (
    <div className="min-h-screen bg-paper selection:bg-signal selection:text-white">
      <Navbar />
      <main>
        <Hero />
      </main>
    </div>
  );
}
