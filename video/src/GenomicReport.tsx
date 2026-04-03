import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
} from "remotion";

interface Slide {
  type: "title" | "finding" | "lifestyle" | "trait" | "pharma" | "outro";
  title: string;
  subtitle?: string;
  body?: string;
  significance?: "critical" | "high" | "moderate" | "low";
  gene?: string;
  icon?: string;
  color?: string;
  items?: string[];
}

interface Props {
  slides: Slide[];
  framesPerSlide: number;
}

const COLORS = {
  bg: "#0f0f13",
  card: "#1a1a24",
  accent: "#00d4aa",
  accentDim: "#00d4aa33",
  critical: "#ff4444",
  criticalDim: "#ff444422",
  high: "#ff8800",
  highDim: "#ff880022",
  moderate: "#ffcc00",
  moderateDim: "#ffcc0022",
  low: "#44cc66",
  text: "#ffffff",
  muted: "#8888aa",
};

const sigColor = (sig?: string) => {
  switch (sig) {
    case "critical": return COLORS.critical;
    case "high": return COLORS.high;
    case "moderate": return COLORS.moderate;
    default: return COLORS.accent;
  }
};

// ─── SVG Icon Components ───────────────────────────────────────

const IconHeart: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 88C50 88 10 62 10 36C10 22 22 12 34 12C42 12 48 17 50 22C52 17 58 12 66 12C78 12 90 22 90 36C90 62 50 88 50 88Z"
      fill={color}
      opacity={0.2}
    />
    <path
      d="M50 88C50 88 10 62 10 36C10 22 22 12 34 12C42 12 48 17 50 22C52 17 58 12 66 12C78 12 90 22 90 36C90 62 50 88 50 88Z"
      stroke={color}
      strokeWidth={4}
      fill="none"
    />
  </svg>
);

const IconShield: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 8L14 26V50C14 72 30 90 50 96C70 90 86 72 86 50V26L50 8Z"
      fill={color}
      opacity={0.15}
    />
    <path
      d="M50 8L14 26V50C14 72 30 90 50 96C70 90 86 72 86 50V26L50 8Z"
      stroke={color}
      strokeWidth={3.5}
      fill="none"
    />
    <path d="M36 52L46 62L66 40" stroke={color} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const IconPill: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <rect x="22" y="34" width="56" height="32" rx="16" fill={color} opacity={0.15} stroke={color} strokeWidth={3.5} />
    <line x1="50" y1="34" x2="50" y2="66" stroke={color} strokeWidth={3} />
    <rect x="50" y="34" width="28" height="32" rx="0" fill={color} opacity={0.25} />
    <path d="M78 34C78 34 78 34 78 34" stroke="none" />
    <rect x="50" y="34" width="28" height="32" rx="0" fill={color} opacity={0.1} style={{ clipPath: "inset(0 0 0 0 round 0 16px 16px 0)" }} />
  </svg>
);

const IconDNA: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path d="M30 10C30 10 30 30 50 50C70 70 70 90 70 90" stroke={color} strokeWidth={4} strokeLinecap="round" />
    <path d="M70 10C70 10 70 30 50 50C30 70 30 90 30 90" stroke={color} strokeWidth={4} strokeLinecap="round" />
    <line x1="32" y1="22" x2="68" y2="22" stroke={color} strokeWidth={2.5} opacity={0.5} />
    <line x1="28" y1="40" x2="72" y2="40" stroke={color} strokeWidth={2.5} opacity={0.5} />
    <line x1="28" y1="60" x2="72" y2="60" stroke={color} strokeWidth={2.5} opacity={0.5} />
    <line x1="32" y1="78" x2="68" y2="78" stroke={color} strokeWidth={2.5} opacity={0.5} />
  </svg>
);

const IconLeaf: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 90C50 90 20 70 20 40C20 20 40 10 60 10C80 10 90 30 90 40C90 60 60 70 50 90Z"
      fill={color}
      opacity={0.15}
    />
    <path
      d="M50 90C50 90 20 70 20 40C20 20 40 10 60 10C80 10 90 30 90 40C90 60 60 70 50 90Z"
      stroke={color}
      strokeWidth={3.5}
      fill="none"
    />
    <path d="M50 90C50 90 50 60 65 35" stroke={color} strokeWidth={2.5} strokeLinecap="round" />
  </svg>
);

const IconStar: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 10L60 38H90L66 56L76 84L50 68L24 84L34 56L10 38H40L50 10Z"
      fill={color}
      opacity={0.15}
    />
    <path
      d="M50 10L60 38H90L66 56L76 84L50 68L24 84L34 56L10 38H40L50 10Z"
      stroke={color}
      strokeWidth={3}
      fill="none"
    />
  </svg>
);

const IconWarning: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path d="M50 12L8 88H92L50 12Z" fill={color} opacity={0.15} stroke={color} strokeWidth={3.5} strokeLinejoin="round" />
    <line x1="50" y1="40" x2="50" y2="62" stroke={color} strokeWidth={5} strokeLinecap="round" />
    <circle cx="50" cy="74" r="3.5" fill={color} />
  </svg>
);

const IconBrain: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 85V50M50 50C40 50 25 45 25 32C25 20 35 15 42 15C42 10 48 5 55 8C62 5 70 10 70 18C78 18 85 25 82 35C85 42 80 50 70 50C60 50 50 50 50 50Z"
      fill={color}
      opacity={0.15}
    />
    <path
      d="M50 85V50M50 50C40 50 25 45 25 32C25 20 35 15 42 15C42 10 48 5 55 8C62 5 70 10 70 18C78 18 85 25 82 35C85 42 80 50 70 50C60 50 50 50 50 50Z"
      stroke={color}
      strokeWidth={3.5}
      fill="none"
      strokeLinecap="round"
    />
  </svg>
);

// Pick icon based on slide content
const SlideIcon: React.FC<{ slide: Slide; color: string; size: number }> = ({ slide, color, size }) => {
  const title = (slide.title || "").toLowerCase();
  const gene = (slide.gene || "").toLowerCase();

  if (slide.significance === "critical") return <IconWarning color={color} size={size} />;
  if (title.includes("clot") || title.includes("heart") || title.includes("cardio")) return <IconHeart color={color} size={size} />;
  if (title.includes("diabetes") || title.includes("weight") || title.includes("iron")) return <IconShield color={color} size={size} />;
  if (title.includes("alzheimer") || title.includes("brain") || title.includes("stress") || title.includes("focus")) return <IconBrain color={color} size={size} />;
  if (title.includes("medication") || title.includes("plavix") || title.includes("warfarin") || title.includes("caffeine") || title.includes("process")) return <IconPill color={color} size={size} />;
  if (title.includes("lifestyle") || title.includes("what you") || title.includes("folate")) return <IconLeaf color={color} size={size} />;
  if (title.includes("fun") || title.includes("trait") || title.includes("eye") || title.includes("athletic")) return <IconStar color={color} size={size} />;
  return <IconDNA color={color} size={size} />;
};

// ─── Animated background ───────────────────────────────────────

const DNABackground: React.FC = () => {
  const frame = useCurrentFrame();
  const dots = [];
  for (let i = 0; i < 24; i++) {
    const y = ((i * 85 + frame * 0.4) % 2100) - 100;
    const x1 = 540 + Math.sin((y + frame) * 0.008) * 240;
    const x2 = 540 - Math.sin((y + frame) * 0.008) * 240;
    const opacity = 0.06;
    dots.push(
      <React.Fragment key={i}>
        <div style={{ position: "absolute", left: x1 - 5, top: y, width: 10, height: 10, borderRadius: "50%", background: COLORS.accent, opacity }} />
        <div style={{ position: "absolute", left: x2 - 5, top: y, width: 10, height: 10, borderRadius: "50%", background: COLORS.accent, opacity }} />
        <div style={{ position: "absolute", left: Math.min(x1, x2), top: y + 4, width: Math.abs(x1 - x2), height: 2, background: COLORS.accent, opacity: opacity * 0.4 }} />
      </React.Fragment>
    );
  }
  return <AbsoluteFill style={{ overflow: "hidden" }}>{dots}</AbsoluteFill>;
};

// Floating particles for visual depth
const Particles: React.FC<{ color: string }> = ({ color }) => {
  const frame = useCurrentFrame();
  const particles = [];
  for (let i = 0; i < 12; i++) {
    const seed = i * 137.508; // golden angle
    const x = (Math.sin(seed) * 0.5 + 0.5) * 1080;
    const baseY = (Math.cos(seed * 0.7) * 0.5 + 0.5) * 1920;
    const y = (baseY + frame * (0.3 + (i % 3) * 0.2)) % 2000 - 40;
    const size = 3 + (i % 4) * 2;
    const opacity = 0.04 + Math.sin(frame * 0.03 + i) * 0.02;
    particles.push(
      <div
        key={i}
        style={{
          position: "absolute",
          left: x - size / 2,
          top: y,
          width: size,
          height: size,
          borderRadius: "50%",
          background: color,
          opacity,
        }}
      />
    );
  }
  return <AbsoluteFill style={{ overflow: "hidden" }}>{particles}</AbsoluteFill>;
};

// ─── Slide transitions ─────────────────────────────────────────

const FadeInUp: React.FC<{ children: React.ReactNode; delay?: number; distance?: number }> = ({
  children, delay = 0, distance = 50,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const y = spring({ frame: frame - delay, fps, from: distance, to: 0, config: { damping: 14, mass: 0.8 } });
  const opacity = interpolate(frame, [delay, delay + 25], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return <div style={{ transform: `translateY(${y}px)`, opacity }}>{children}</div>;
};

// ─── Title slide ───────────────────────────────────────────────

const TitleSlide: React.FC<{ slide: Slide }> = ({ slide }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const lineWidth = spring({ frame: frame - 15, fps, from: 0, to: 500, config: { damping: 15 } });
  const iconScale = spring({ frame: frame - 5, fps, from: 0, to: 1, config: { damping: 10 } });
  const iconRotate = interpolate(frame, [0, 300], [0, 360], { extrapolateRight: "extend" });

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(170deg, ${COLORS.bg} 0%, #0a1628 50%, #0f0f13 100%)`,
        justifyContent: "center",
        alignItems: "center",
        padding: 80,
      }}
    >
      <DNABackground />
      <Particles color={COLORS.accent} />

      {/* Large rotating DNA icon */}
      <div style={{ position: "absolute", top: 200, opacity: 0.12, transform: `scale(${iconScale}) rotate(${iconRotate}deg)` }}>
        <IconDNA color={COLORS.accent} size={300} />
      </div>

      <FadeInUp delay={0} distance={60}>
        <div style={{ textAlign: "center", zIndex: 1 }}>
          <div style={{ fontSize: 34, color: COLORS.accent, fontWeight: 600, letterSpacing: 8, textTransform: "uppercase", marginBottom: 32 }}>
            Genomic Analysis
          </div>
          <div style={{ fontSize: 78, color: COLORS.text, fontWeight: 800, lineHeight: 1.15, marginBottom: 24 }}>
            {slide.title}
          </div>
          <div
            style={{
              width: lineWidth,
              height: 4,
              background: `linear-gradient(90deg, transparent, ${COLORS.accent}, transparent)`,
              margin: "0 auto 32px",
            }}
          />
          <FadeInUp delay={20}>
            <div style={{ fontSize: 30, color: COLORS.muted, lineHeight: 1.6 }}>
              {slide.subtitle}
            </div>
          </FadeInUp>
        </div>
      </FadeInUp>
    </AbsoluteFill>
  );
};

// ─── Finding slide ─────────────────────────────────────────────

const FindingSlide: React.FC<{ slide: Slide }> = ({ slide }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const color = sigColor(slide.significance);
  const badgeScale = spring({ frame: frame - 5, fps, from: 0, to: 1, config: { damping: 10 } });
  const iconScale = spring({ frame: frame - 3, fps, from: 0.5, to: 1, config: { damping: 12 } });

  // Pulsing glow for critical/high
  const isPulsing = slide.significance === "critical" || slide.significance === "high";
  const glowOpacity = isPulsing ? 0.12 + Math.sin(frame * 0.08) * 0.04 : 0;
  const glowScale = isPulsing ? 1 + Math.sin(frame * 0.06) * 0.05 : 1;

  return (
    <AbsoluteFill style={{ background: COLORS.bg, padding: 70, justifyContent: "center" }}>
      <DNABackground />
      <Particles color={color} />

      {/* Background glow */}
      {isPulsing && (
        <div
          style={{
            position: "absolute",
            top: "20%",
            left: "10%",
            width: "80%",
            height: "50%",
            borderRadius: "50%",
            background: `radial-gradient(circle, ${color}${Math.round(glowOpacity * 255).toString(16).padStart(2, "0")} 0%, transparent 70%)`,
            filter: "blur(80px)",
            transform: `scale(${glowScale})`,
          }}
        />
      )}

      {/* Large icon top-right */}
      <div style={{ position: "absolute", top: 120, right: 60, opacity: 0.15, transform: `scale(${iconScale})`, zIndex: 0 }}>
        <SlideIcon slide={slide} color={color} size={220} />
      </div>

      <div style={{ zIndex: 1 }}>
        <FadeInUp delay={0}>
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 24 }}>
            {/* Inline icon */}
            <div style={{ transform: `scale(${badgeScale})`, flexShrink: 0 }}>
              <SlideIcon slide={slide} color={color} size={56} />
            </div>

            {/* Gene badge */}
            {slide.gene && (
              <div
                style={{
                  display: "inline-block",
                  background: `${color}22`,
                  border: `2px solid ${color}`,
                  borderRadius: 50,
                  padding: "10px 28px",
                  fontSize: 24,
                  fontWeight: 700,
                  color,
                  letterSpacing: 2,
                  transform: `scale(${badgeScale})`,
                }}
              >
                {slide.gene}
              </div>
            )}

            {/* Significance badge */}
            {slide.significance && (
              <div
                style={{
                  display: "inline-block",
                  background: color,
                  borderRadius: 50,
                  padding: "10px 24px",
                  fontSize: 20,
                  fontWeight: 700,
                  color: "#000",
                  textTransform: "uppercase",
                  letterSpacing: 1.5,
                  transform: `scale(${badgeScale})`,
                }}
              >
                {slide.significance}
              </div>
            )}
          </div>
        </FadeInUp>

        {/* Title */}
        <FadeInUp delay={8}>
          <div style={{ fontSize: 52, fontWeight: 800, color: COLORS.text, lineHeight: 1.2, marginBottom: 24 }}>
            {slide.title}
          </div>
        </FadeInUp>

        {/* Divider line */}
        <FadeInUp delay={12}>
          <div style={{ width: 120, height: 4, background: color, borderRadius: 2, marginBottom: 28 }} />
        </FadeInUp>

        {/* Body */}
        <FadeInUp delay={18}>
          <div style={{ fontSize: 28, color: "#dddde8", lineHeight: 1.65, maxWidth: 920, marginBottom: 28 }}>
            {slide.body}
          </div>
        </FadeInUp>

        {/* Action recommendation */}
        {slide.subtitle && (
          <FadeInUp delay={30}>
            <div
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: 16,
                maxWidth: 920,
                background: `${COLORS.accent}10`,
                borderLeft: `5px solid ${COLORS.accent}`,
                borderRadius: "0 12px 12px 0",
                padding: "18px 24px",
              }}
            >
              <div style={{ flexShrink: 0, marginTop: 2 }}>
                <IconLeaf color={COLORS.accent} size={32} />
              </div>
              <div style={{ fontSize: 24, color: COLORS.accent, fontWeight: 600, lineHeight: 1.55 }}>
                {slide.subtitle}
              </div>
            </div>
          </FadeInUp>
        )}
      </div>
    </AbsoluteFill>
  );
};

// ─── Lifestyle slide ───────────────────────────────────────────

const LifestyleSlide: React.FC<{ slide: Slide }> = ({ slide }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const isLifestyle = (slide.title || "").toLowerCase().includes("what you");
  const isFun = (slide.title || "").toLowerCase().includes("fun");
  const headerColor = isFun ? "#ff88cc" : COLORS.accent;
  const HeaderIcon = isFun ? IconStar : isLifestyle ? IconLeaf : IconPill;

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(170deg, ${isFun ? "#1a0a18" : "#0a1a15"} 0%, ${COLORS.bg} 100%)`,
        padding: 70,
        justifyContent: "center",
      }}
    >
      <DNABackground />
      <Particles color={headerColor} />

      {/* Large background icon */}
      <div style={{ position: "absolute", bottom: 100, right: 40, opacity: 0.06 }}>
        <HeaderIcon color={headerColor} size={350} />
      </div>

      <div style={{ zIndex: 1 }}>
        <FadeInUp delay={0}>
          <div style={{ display: "flex", alignItems: "center", gap: 20, marginBottom: 36 }}>
            <HeaderIcon color={headerColor} size={52} />
            <div style={{ fontSize: 46, fontWeight: 800, color: COLORS.text, lineHeight: 1.2 }}>
              {slide.title}
            </div>
          </div>
        </FadeInUp>

        {slide.items?.map((item, i) => {
          const colonIdx = item.indexOf(': ');
          const itemTitle = colonIdx > 0 ? item.slice(0, colonIdx) : '';
          const itemBody = colonIdx > 0 ? item.slice(colonIdx + 2) : item;
          return (
            <FadeInUp key={i} delay={15 + i * 18}>
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: 18,
                  marginBottom: 22,
                  background: `${headerColor}08`,
                  borderRadius: 12,
                  padding: "14px 20px",
                }}
              >
                <div style={{ width: 10, height: 10, borderRadius: "50%", background: headerColor, marginTop: 10, flexShrink: 0 }} />
                <div style={{ fontSize: 24, color: "#dddde8", lineHeight: 1.55 }}>
                  {itemTitle && <span style={{ color: headerColor, fontWeight: 700 }}>{itemTitle}: </span>}
                  {itemBody}
                </div>
              </div>
            </FadeInUp>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ─── Outro slide ───────────────────────────────────────────────

const OutroSlide: React.FC<{ slide: Slide }> = ({ slide }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const iconScale = spring({ frame: frame - 10, fps, from: 0, to: 1, config: { damping: 12 } });
  const iconRotate = interpolate(frame, [0, 600], [0, 360], { extrapolateRight: "extend" });

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(170deg, ${COLORS.bg} 0%, #0a1628 100%)`,
        justifyContent: "center",
        alignItems: "center",
        padding: 80,
      }}
    >
      <DNABackground />
      <Particles color={COLORS.accent} />

      {/* Rotating DNA behind */}
      <div style={{ position: "absolute", opacity: 0.08, transform: `scale(${iconScale}) rotate(${iconRotate}deg)` }}>
        <IconDNA color={COLORS.accent} size={400} />
      </div>

      <FadeInUp delay={0} distance={40}>
        <div style={{ textAlign: "center", zIndex: 1 }}>
          <div style={{ marginBottom: 32, transform: `scale(${iconScale})` }}>
            <IconShield color={COLORS.accent} size={90} />
          </div>
          <div style={{ fontSize: 60, fontWeight: 800, color: COLORS.text, marginBottom: 32, lineHeight: 1.2 }}>
            {slide.title}
          </div>
          <FadeInUp delay={15}>
            <div style={{ fontSize: 28, color: "#bbbbcc", lineHeight: 1.7, maxWidth: 850 }}>
              {slide.body}
            </div>
          </FadeInUp>
          <FadeInUp delay={30}>
            <div style={{ marginTop: 50, fontSize: 22, color: COLORS.accent, letterSpacing: 4, textTransform: "uppercase", fontWeight: 600 }}>
              SNPInsight Genomic Analysis
            </div>
          </FadeInUp>
        </div>
      </FadeInUp>
    </AbsoluteFill>
  );
};

// ─── Main composition ──────────────────────────────────────────

export const GenomicReport: React.FC<Props> = ({ slides, framesPerSlide }) => {
  return (
    <AbsoluteFill style={{ background: COLORS.bg, fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" }}>
      <Audio src={staticFile("ambient.wav")} volume={0.35} />
      {slides.map((slide, i) => (
        <Sequence key={i} from={i * framesPerSlide} durationInFrames={framesPerSlide}>
          {slide.type === "title" && <TitleSlide slide={slide} />}
          {slide.type === "finding" && <FindingSlide slide={slide} />}
          {slide.type === "pharma" && <FindingSlide slide={slide} />}
          {slide.type === "lifestyle" && <LifestyleSlide slide={slide} />}
          {slide.type === "trait" && <FindingSlide slide={slide} />}
          {slide.type === "outro" && <OutroSlide slide={slide} />}
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
