import { motion, type Variants } from "motion/react";
import type { ModeKey } from "@/types/api";
import { cn } from "@/lib/utils";

/* Ilustrações originais de cada modo (SVG, sem mídia paga). Cada uma mostra o que o modo faz de verdade:
   onde ficam as mãos, como a câmera se move e o que acontece em cena. Animam de leve quando o cartão recebe o
   ponteiro ou o foco (o pai controla "rest"/"hover"); com movimento reduzido, ficam paradas. */

const ease = [0.2, 0.8, 0.2, 1] as const;
const t = { duration: 0.5, ease };

function Frame({ children, dark = false, className }: { children: React.ReactNode; dark?: boolean; className?: string }) {
  return (
    <svg viewBox="0 0 180 220" className={cn("block h-full w-full", className)} aria-hidden fill="none">
      <defs>
        <linearGradient id="art-bg" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="var(--surface-2)" />
          <stop offset="1" stopColor="var(--surface-3)" />
        </linearGradient>
        <linearGradient id="art-bg-dark" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1a1a1e" />
          <stop offset="1" stopColor="#0b0b0d" />
        </linearGradient>
        <radialGradient id="art-spot" cx="0.5" cy="0" r="1">
          <stop offset="0" stopColor="#fff" stopOpacity="0.32" />
          <stop offset="0.6" stopColor="#fff" stopOpacity="0.04" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="art-product" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--brand)" />
          <stop offset="1" stopColor="var(--brand-hover)" />
        </linearGradient>
      </defs>
      <rect x="-140" width="460" height="220" fill={dark ? "url(#art-bg-dark)" : "url(#art-bg)"} />
      {children}
    </svg>
  );
}

/** Antebraço estilizado: manga + mão com dedos em cápsula. `angle` gira a partir do pulso. */
function Arm({ x, y, angle = 0, flip = false, tone = "var(--foreground)" }: { x: number; y: number; angle?: number; flip?: boolean; tone?: string }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${angle}) scale(${flip ? -1 : 1} 1)`}>
      <rect x="-13" y="0" width="26" height="70" rx="11" fill="var(--surface)" stroke="var(--border-strong)" />
      <rect x="-14" y="-2" width="28" height="10" rx="5" fill="var(--surface-3)" />
      <g fill={tone} opacity="0.86">
        <rect x="-12" y="-28" width="24" height="30" rx="11" />
        <rect x="-11" y="-46" width="6" height="22" rx="3" />
        <rect x="-4" y="-50" width="6" height="26" rx="3" />
        <rect x="3" y="-47" width="6" height="23" rx="3" />
        <rect x="9" y="-38" width="5.5" height="16" rx="2.75" />
        <rect x="-19" y="-22" width="6" height="18" rx="3" transform="rotate(-28 -16 -13)" />
      </g>
    </g>
  );
}

function Product({ x, y, scale = 1 }: { x: number; y: number; scale?: number }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${scale})`}>
      <rect x="-9" y="-46" width="18" height="9" rx="3" fill="var(--foreground)" opacity="0.85" />
      <rect x="-17" y="-38" width="34" height="62" rx="9" fill="url(#art-product)" />
      <rect x="-11" y="-28" width="5" height="40" rx="2.5" fill="#fff" opacity="0.28" />
      <rect x="-9" y="2" width="18" height="10" rx="2" fill="#fff" opacity="0.22" />
    </g>
  );
}

const lift: Variants = { rest: { y: 0 }, hover: { y: -8, transition: t } };
const flapL: Variants = { rest: { rotate: 0 }, hover: { rotate: -28, transition: t } };
const flapR: Variants = { rest: { rotate: 0 }, hover: { rotate: 28, transition: t } };
const pulse: Variants = { rest: { opacity: 0.55, scale: 1 }, hover: { opacity: 1, scale: 1.08, transition: t } };
const slide: Variants = { rest: { x: 0 }, hover: { x: 14, transition: { duration: 0.8, ease } } };
const bars: Variants = { rest: { scaleY: 0.5 }, hover: { scaleY: 1, transition: { duration: 0.35, ease } } };
const fanL: Variants = { rest: { rotate: -6, x: 0 }, hover: { rotate: -12, x: -8, transition: t } };
const fanR: Variants = { rest: { rotate: 6, x: 0 }, hover: { rotate: 12, x: 8, transition: t } };

function Unboxing() {
  return (
    <Frame>
      <ellipse cx="90" cy="168" rx="62" ry="8" fill="var(--foreground)" opacity="0.06" />
      <motion.g variants={lift} style={{ originX: "90px", originY: "120px" }}>
        <Product x={90} y={112} scale={0.78} />
      </motion.g>
      {/* caixa */}
      <rect x="46" y="112" width="88" height="56" rx="4" fill="#c9a77c" />
      <rect x="46" y="112" width="88" height="10" fill="#b8956a" />
      <motion.rect variants={flapL} x="46" y="104" width="44" height="10" rx="2" fill="#d9bb93" style={{ originX: "46px", originY: "112px" }} />
      <motion.rect variants={flapR} x="90" y="104" width="44" height="10" rx="2" fill="#d9bb93" style={{ originX: "134px", originY: "112px" }} />
      <Arm x={34} y={196} angle={34} />
      <Arm x={146} y={196} angle={-34} flip />
    </Frame>
  );
}

function Review() {
  return (
    <Frame>
      <motion.g variants={lift}>
        <Product x={92} y={104} scale={1.05} />
        <Arm x={98} y={178} angle={-6} />
      </motion.g>
      <motion.g variants={pulse} style={{ originX: "70px", originY: "82px" }} stroke="var(--brand)" strokeWidth="2.4" strokeLinecap="round">
        <path d="M52 66v-8h8M80 58h8v8M88 98v8h-8M60 106h-8v-8" />
      </motion.g>
      <rect x="12" y="14" width="40" height="14" rx="7" fill="var(--surface)" stroke="var(--border-strong)" />
      <circle cx="21" cy="21" r="3" fill="var(--brand)" />
      <rect x="27" y="19" width="18" height="4" rx="2" fill="var(--muted-foreground)" opacity="0.5" />
    </Frame>
  );
}

function Ugc() {
  return (
    <Frame>
      <rect x="12" y="14" width="66" height="22" rx="11" fill="var(--surface)" stroke="var(--border-strong)" />
      <g fill="var(--brand)">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <motion.rect
            key={i}
            variants={bars}
            x={22 + i * 8}
            y={18}
            width="4"
            height="14"
            rx="2"
            style={{ originY: "25px" }}
            transition={{ delay: i * 0.04 }}
          />
        ))}
      </g>
      <rect x="128" y="14" width="40" height="18" rx="9" fill="var(--foreground)" />
      <text x="148" y="26.5" textAnchor="middle" fontSize="9" fontWeight="600" fill="var(--background)" fontFamily="inherit">
        0:02
      </text>
      <motion.g variants={lift}>
        <Product x={104} y={112} scale={1.25} />
        <Arm x={118} y={196} angle={-14} />
      </motion.g>
      <rect x="22" y="182" width="74" height="10" rx="5" fill="var(--foreground)" opacity="0.8" />
      <rect x="32" y="196" width="54" height="8" rx="4" fill="var(--foreground)" opacity="0.35" />
    </Frame>
  );
}

function Cinematic() {
  return (
    <Frame dark>
      <motion.path variants={pulse} d="M70 0h40l46 176H24z" fill="url(#art-spot)" style={{ originX: "90px", originY: "0px" }} />
      <ellipse cx="90" cy="168" rx="40" ry="9" fill="#2a2a30" />
      <rect x="50" y="150" width="80" height="18" fill="#222227" />
      <ellipse cx="90" cy="150" rx="40" ry="9" fill="#34343b" />
      <Product x={90} y={122} scale={1.02} />
      <path d="M107 86v58" stroke="var(--brand)" strokeWidth="1.6" strokeLinecap="round" opacity="0.9" />
      <g stroke="#ffffff" strokeOpacity="0.35" strokeWidth="1.5" strokeLinecap="round">
        <path d="M30 196h120" strokeDasharray="2 5" />
      </g>
      <motion.g variants={slide}>
        <rect x="34" y="187" width="26" height="16" rx="4" fill="#f2f2f0" />
        <circle cx="47" cy="195" r="4.5" fill="#0c0c0e" />
        <circle cx="47" cy="195" r="2" fill="var(--brand)" />
      </motion.g>
    </Frame>
  );
}

function Demo() {
  return (
    <Frame>
      <path d="M8 150 L54 108 H172 L172 150 Z" fill="var(--surface)" stroke="var(--border-strong)" />
      <path d="M8 150 H172 V160 H8 Z" fill="var(--surface-3)" />
      <Product x={112} y={116} scale={0.86} />
      <g fontFamily="inherit" fontSize="9" fontWeight="700" textAnchor="middle">
        {[
          [36, 42],
          [80, 30],
          [124, 42],
        ].map(([cx, cy], i) => (
          <motion.g key={i} variants={pulse} transition={{ delay: i * 0.08 }} style={{ originX: `${cx}px`, originY: `${cy}px` }}>
            <circle cx={cx} cy={cy} r="10" fill={i === 1 ? "var(--brand)" : "var(--surface)"} stroke="var(--border-strong)" />
            <text x={cx} y={(cy ?? 0) + 3.2} fill={i === 1 ? "#fff" : "var(--foreground)"}>
              {i + 1}
            </text>
          </motion.g>
        ))}
      </g>
      <path d="M46 42h22M92 42h22" stroke="var(--border-strong)" strokeWidth="2" strokeLinecap="round" strokeDasharray="1 5" />
      <motion.g variants={slide}>
        <Arm x={30} y={146} angle={64} />
      </motion.g>
    </Frame>
  );
}

function Auto() {
  const card = (x: number, child: React.ReactNode, v: Variants) => (
    <motion.g variants={v} style={{ originX: "90px", originY: "200px" }}>
      <rect x={x} y="38" width="72" height="128" rx="12" fill="var(--surface)" stroke="var(--border-strong)" />
      {child}
    </motion.g>
  );
  return (
    <Frame>
      {card(30, <rect x="44" y="104" width="44" height="34" rx="4" fill="#c9a77c" />, fanL)}
      {card(78, <rect x="96" y="96" width="36" height="44" rx="8" fill="#26262b" />, fanR)}
      <g>
        <rect x="54" y="30" width="72" height="128" rx="12" fill="var(--surface)" stroke="var(--border-strong)" />
        <Product x={90} y={98} scale={0.72} />
        <circle cx="90" cy="150" r="13" fill="var(--brand)" />
        <path d="M84 150l4 4 8-8" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </Frame>
  );
}

const ART: Record<ModeKey, () => React.JSX.Element> = {
  auto: Auto,
  pov_unboxing: Unboxing,
  pov_review: Review,
  ugc_review: Ugc,
  cinematico: Cinematic,
  demonstracao: Demo,
};

export function ModeArt({ mode, className }: { mode: ModeKey; className?: string }) {
  const A = ART[mode];
  return (
    <div className={cn("overflow-hidden", className)}>
      <A />
    </div>
  );
}
