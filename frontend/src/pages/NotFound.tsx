import { Link } from "react-router-dom";

export function NotFound() {
  return (
    <div className="mx-auto flex max-w-[560px] flex-1 flex-col justify-center gap-3.25 px-8.5 py-13.75 text-white">
      <h1 className="m-0 font-display text-4xl font-extrabold">Page introuvable</h1>
      <p className="m-0 text-on-petrol">Cette conversation n'existe pas sur cet appareil : elles sont gardées dans ton navigateur.</p>
      <Link to="/" className="self-start rounded-xl bg-mint-lt px-5.25 py-3.25 font-semibold text-ink no-underline">
        Nouvelle conversation
      </Link>
    </div>
  );
}
