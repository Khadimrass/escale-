import { Icon } from "./Icon";

export function Logo({ size = 34 }: { size?: number }) {
  return (
    <span className="flex items-center gap-3.25">
      <span
        className="flex items-center justify-center rounded-full border-petrol text-petrol"
        style={{ width: size, height: size, borderWidth: 2.5, transform: "rotate(-12deg)" }}
      >
        <Icon name="plane" size={Math.round(size * 0.5)} stroke={2} />
      </span>
      <span className="font-display font-extrabold tracking-[-0.02em] text-ink" style={{ fontSize: Math.round(size * 0.78) }}>
        Escale
      </span>
    </span>
  );
}

/** Motif de sécurité des passeports : courbes entrelacées. */
export function Guilloche({ w = 760, h = 260, opacity = 0.1 }: { w?: number; h?: number; opacity?: number }) {
  const lines = Array.from({ length: 10 }, (_, k) => {
    const pts = Array.from({ length: 121 }, (_, i) => {
      const x = (w * i) / 120;
      const y = h / 2 + h * 0.32 * Math.sin((i / 120) * Math.PI * 4 + k * 0.6) * Math.cos((i / 120) * Math.PI * 1.5 + k * 0.25);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return <polyline key={k} points={pts.join(" ")} fill="none" stroke="#1F4E5F" strokeWidth="0.9" />;
  });
  return (
    <svg aria-hidden="true" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full" style={{ opacity, backgroundColor: "#7BDAD2" }}>
      {lines}
    </svg>
  );
}

const TONES = { visa: "#5B3FA0", ok: "#2B7348", action: "#8A5A12", check: "#8A5A12" } as const;

export function Stamp({ text, sub, tone, rotate = -4 }: { text: string; sub: string; tone: keyof typeof TONES; rotate?: number }) {
  const color = TONES[tone];
  return (
    <div
      role="img"
      aria-label={`${text}, ${sub}`}
      className="inline-flex flex-col items-center gap-0.75 rounded-xl px-5.25 py-3.25 text-center font-mono"
      style={{ border: `3px double ${color}`, color, transform: `rotate(${rotate}deg)` }}
    >
      <span className="text-[15px] font-semibold tracking-[0.06em]">{text}</span>
      <span className="text-xs tracking-[0.04em]">{sub}</span>
    </div>
  );
}
