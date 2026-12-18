import { Link } from "react-router-dom";
import BrandMark from "../../components/BrandMark";

export default function Scaffold({ title, description }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[#030712] px-6 text-center text-white">
      <BrandMark className="h-12 w-12" inverse />
      <p className="eyebrow mt-6 text-[#FFCC00]">ClassPulse</p>
      <h1 className="mt-2 text-2xl font-black tracking-tight sm:text-3xl">{title}</h1>
      <p className="mt-3 max-w-sm text-sm text-slate-400">{description}</p>
      <Link to="/" className="mt-8 rounded-full border border-white/15 px-5 py-2 text-xs font-bold text-slate-300 hover:bg-white/5">
        Back to home
      </Link>
    </main>
  );
}
