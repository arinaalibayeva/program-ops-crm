"use client";

// The guided tour: dims the page, lights up one thing at a time and explains
// it in a card that glides from place to place. Some steps wait for the person
// to click the lit-up thing, which is how the tour moves between pages.
// Steps are in lib/tour.ts.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, MousePointerClick, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useCohort } from "@/lib/store";
import { TOUR_COLORS, TOUR_STEPS, type TourStep } from "@/lib/tour";
import { useWorkspace } from "@/lib/workspace";
import { cn } from "@/lib/utils";

// Kept for this browser tab, so a reload carries on where it was.
const STEP_KEY = "program-ops-crm:tour-step";
const CARD_WIDTH = 360;
const GAP = 16; // between the lit-up thing and the card
const PAD = 8; // around the lit-up thing

const TourContext = createContext<{ start: () => void }>({ start: () => {} });

/** Starts the tour from anywhere, like the search menu. */
export function useTour() {
  return useContext(TourContext);
}

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
  radius: number;
}

/** The first visible element tagged with this name; hidden dock folders don't count. */
function findTarget(name: string): HTMLElement | undefined {
  for (const el of document.querySelectorAll<HTMLElement>(
    `[data-tour="${name}"]`,
  )) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && !el.closest('[aria-hidden="true"]'))
      return el;
  }
}

function boxOf(el: HTMLElement): Box {
  const r = el.getBoundingClientRect();
  const radius = parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0;
  return {
    x: r.left - PAD,
    y: r.top - PAD,
    w: r.width + PAD * 2,
    h: r.height + PAD * 2,
    radius: Math.min(radius + PAD, (r.height + PAD * 2) / 2),
  };
}

function sameBox(a: Box | undefined, b: Box | undefined) {
  if (!a || !b) return a === b;
  return (
    Math.abs(a.x - b.x) < 0.5 &&
    Math.abs(a.y - b.y) < 0.5 &&
    Math.abs(a.w - b.w) < 0.5 &&
    Math.abs(a.h - b.h) < 0.5
  );
}

/** Going back past two click steps in a row lands on the first, so a closed dock folder opens again. */
function backFrom(index: number): number {
  let i = index - 1;
  while (
    i > 0 &&
    TOUR_STEPS[i].action === "click" &&
    TOUR_STEPS[i - 1].action === "click"
  )
    i--;
  return Math.max(i, 0);
}

export function TourProvider({ children }: { children: React.ReactNode }) {
  const [index, setIndex] = useState<number>();
  const router = useRouter();
  const pathname = usePathname();
  const checked = useRef(false);

  // Opens after signing up (?tour=1), or carries on after a reload.
  useEffect(() => {
    if (checked.current) return;
    checked.current = true;
    const params = new URLSearchParams(window.location.search);
    if (params.get("tour") === "1") {
      setIndex(0);
      router.replace(window.location.pathname);
      return;
    }
    const saved = sessionStorage.getItem(STEP_KEY);
    if (saved !== null && TOUR_STEPS[Number(saved)]) setIndex(Number(saved));
  }, [router]);

  useEffect(() => {
    try {
      if (index === undefined) sessionStorage.removeItem(STEP_KEY);
      else sessionStorage.setItem(STEP_KEY, String(index));
    } catch {
      // Storage unavailable: a reload just ends the tour.
    }
  }, [index]);

  // Each step lives on a page; go there if needed. A dock click usually already
  // has, so wait a moment rather than open the page twice.
  const step = index === undefined ? undefined : TOUR_STEPS[index];
  useEffect(() => {
    const path = step?.path;
    if (!path || pathname === path) return;
    const timer = setTimeout(() => {
      if (window.location.pathname !== path) router.push(path);
    }, 400);
    return () => clearTimeout(timer);
  }, [step, pathname, router]);

  const start = useCallback(() => setIndex(0), []);
  const end = useCallback(() => setIndex(undefined), []);
  const value = useMemo(() => ({ start }), [start]);
  const next = useCallback(
    () =>
      setIndex((i) =>
        i !== undefined && i + 1 < TOUR_STEPS.length ? i + 1 : undefined,
      ),
    [],
  );
  const back = useCallback(
    () => setIndex((i) => (i === undefined ? i : backFrom(i))),
    [],
  );
  const finish = useCallback(
    (to?: string) => {
      setIndex(undefined);
      if (to) router.push(to);
    },
    [router],
  );

  return (
    <TourContext.Provider value={value}>
      {children}
      {index !== undefined && step && (
        <TourOverlay
          step={step}
          index={index}
          onNext={next}
          onBack={back}
          onEnd={end}
          onFinish={finish}
        />
      )}
    </TourContext.Provider>
  );
}

function TourOverlay({
  step,
  index,
  onNext,
  onBack,
  onEnd,
  onFinish,
}: {
  step: TourStep;
  index: number;
  onNext: () => void;
  onBack: () => void;
  onEnd: () => void;
  onFinish: (to?: string) => void;
}) {
  const { data } = useCohort();
  const workspace = useWorkspace();
  const title = typeof step.title === "function" ? step.title(workspace) : step.title;
  const body = typeof step.body === "function" ? step.body(workspace) : step.body;
  const [box, setBox] = useState<Box>();
  const [viewport, setViewport] = useState({ w: 0, h: 0 });
  const [cardHeight, setCardHeight] = useState(0);
  const card = useRef<HTMLDivElement>(null);
  const scrolled = useRef<string>(undefined);

  // Follow the target every frame: pages load, folders fan out, the dock grows on hover.
  useEffect(() => {
    let frame = 0;
    let missing = 0;
    function tick() {
      setViewport((v) =>
        v.w === window.innerWidth && v.h === window.innerHeight
          ? v
          : { w: window.innerWidth, h: window.innerHeight },
      );
      const el = step.target ? findTarget(step.target) : undefined;
      if (el) {
        missing = 0;
        if (scrolled.current !== step.id) {
          scrolled.current = step.id;
          const r = el.getBoundingClientRect();
          if (r.top < 0 || r.bottom > window.innerHeight)
            el.scrollIntoView({ block: "center", behavior: "smooth" });
        }
        const next = boxOf(el);
        setBox((b) => (sameBox(b, next) ? b : next));
      } else {
        setBox(undefined);
        // A click step whose target never shows (a dock folder that closed): step back.
        if (step.target && step.action === "click" && ++missing > 90) {
          missing = 0;
          onBack();
        }
      }
      if (card.current) {
        const h = card.current.offsetHeight;
        setCardHeight((old) => (old === h ? old : h));
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [step, onBack]);

  // Click steps carry on when the lit-up thing is clicked; the click still does its job.
  useEffect(() => {
    if (step.action !== "click" || !step.target) return;
    const target = step.target;
    function onClick(e: MouseEvent) {
      if ((e.target as Element | null)?.closest(`[data-tour="${target}"]`))
        setTimeout(onNext, 0);
    }
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, [step, onNext]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onEnd();
      else if (e.key === "ArrowRight" && step.action !== "click") onNext();
      else if (e.key === "ArrowLeft" && index > 0) onBack();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [step, index, onNext, onBack, onEnd]);

  const centred = !step.target || !box;
  const accent = TOUR_COLORS[step.color];
  const Icon = step.icon;
  // Filled buttons wear the step's colour; every tour button is a pill.
  const pill = "rounded-full px-4";
  const filled = { background: accent, color: "white" };
  const first = index === 0;
  const last = index === TOUR_STEPS.length - 1;
  // The dots count the steps between the welcome and the end.
  const total = TOUR_STEPS.length - 2;

  // Below the target if it fits, otherwise above; never off screen.
  let cardPos: React.CSSProperties;
  if (centred) {
    cardPos = {
      left: viewport.w / 2 - CARD_WIDTH / 2,
      top: viewport.h / 2 - cardHeight / 2,
    };
  } else {
    const below = box.y + box.h + GAP;
    const top =
      below + cardHeight + GAP < viewport.h ? below : box.y - GAP - cardHeight;
    const left = Math.min(
      Math.max(box.x + box.w / 2 - CARD_WIDTH / 2, GAP),
      viewport.w - CARD_WIDTH - GAP,
    );
    cardPos = { left, top: Math.max(top, GAP) };
  }

  // Everything outside the target ignores the mouse; on click steps the target can be clicked.
  const hole =
    box && step.action === "click"
      ? ` M${box.x} ${box.y}h${box.w}v${box.h}h${-box.w}Z`
      : "";
  const blocker = `path(evenodd, "M0 0H${viewport.w}V${viewport.h}H0Z${hole}")`;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="tour-title"
      className="pointer-events-none fixed inset-0 z-[60]"
    >
      {/* Catches clicks outside the target, without closing a dock folder that's open. */}
      <div
        className="pointer-events-auto absolute inset-0"
        style={{ clipPath: blocker }}
        onPointerDown={(e) => e.stopPropagation()}
        onClick={(e) => e.stopPropagation()}
      />

      {/* The spotlight: a box whose huge shadow dims everything else. */}
      <div
        aria-hidden
        className="pointer-events-none fixed transition-all duration-500 ease-[cubic-bezier(.2,.8,.2,1)] motion-reduce:transition-none"
        style={
          centred
            ? {
                left: viewport.w / 2,
                top: viewport.h / 2,
                width: 0,
                height: 0,
                borderRadius: 999,
                boxShadow: "0 0 0 9999px rgb(15 23 42 / 0.55)",
              }
            : {
                left: box.x,
                top: box.y,
                width: box.w,
                height: box.h,
                borderRadius: box.radius,
                boxShadow: `0 0 0 9999px rgb(15 23 42 / 0.55), 0 0 0 2.5px ${accent}, 0 0 32px 6px ${accent}80`,
              }
        }
      />
      {/* A ring that pulses on things to click. */}
      {!centred && step.action === "click" && (
        <div
          aria-hidden
          className="pointer-events-none fixed animate-ping border-2 motion-reduce:animate-none"
          style={{
            borderColor: accent,
            left: box.x,
            top: box.y,
            width: box.w,
            height: box.h,
            borderRadius: box.radius,
            animationDuration: "1.6s",
          }}
        />
      )}

      <div
        ref={card}
        key={step.id}
        className={cn(
          "pointer-events-auto fixed rounded-3xl border bg-card p-5 text-card-foreground shadow-2xl",
          "transition-[left,top] duration-500 ease-[cubic-bezier(.2,.8,.2,1)] motion-reduce:transition-none",
          "animate-in fade-in zoom-in-95 slide-in-from-bottom-2 duration-300",
          // Hidden until measured, so it doesn't flash in the corner.
          cardHeight === 0 && "opacity-0",
        )}
        style={{ width: CARD_WIDTH, ...cardPos }}
      >
        {last && <Confetti />}
        <div
          className={cn(
            "mb-3 flex items-center justify-center text-white shadow-md transition-colors duration-500",
            first || last ? "size-12 rounded-2xl" : "size-9 rounded-xl",
          )}
          style={{
            background:
              first || last
                ? `linear-gradient(135deg, ${TOUR_COLORS.blue}, ${TOUR_COLORS.purple} 55%, ${TOUR_COLORS.pink})`
                : `linear-gradient(135deg, ${accent}, ${accent}cc)`,
          }}
        >
          <Icon
            className={cn(
              first || last ? "size-6" : "size-[18px]",
              first && "animate-pulse",
            )}
          />
        </div>
        <div className="flex items-start justify-between gap-3">
          <h2 id="tour-title" className="text-base font-semibold">
            {first && data.organization?.name
              ? `Welcome to ${data.organization.name}`
              : title}
          </h2>
          {!first && !last && (
            <button
              type="button"
              onClick={onEnd}
              aria-label="End the tour"
              className="-mt-1 -mr-1 rounded-full p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <X className="size-4" />
            </button>
          )}
        </div>
        <p className="mt-1.5 text-sm text-muted-foreground">{body}</p>

        {step.action === "click" && (
          <p
            className="mt-3 flex items-center gap-1.5 text-xs font-medium"
            style={{ color: accent }}
          >
            <MousePointerClick className="size-3.5" /> Click the highlighted
            button to carry on
          </p>
        )}

        <div className="mt-5 flex items-center justify-between gap-3">
          {first ? (
            <>
              <Button
                variant="ghost"
                size="sm"
                className={pill}
                onClick={onEnd}
              >
                Skip tour
              </Button>
              <Button
                size="sm"
                className={cn(pill, "hover:brightness-110")}
                style={filled}
                onClick={onNext}
              >
                Show me around <ArrowRight />
              </Button>
            </>
          ) : last ? (
            <>
              <Button
                variant="ghost"
                size="sm"
                className={pill}
                onClick={() => onFinish()}
              >
                Done
              </Button>
              <Button
                size="sm"
                className={cn(pill, "hover:brightness-110")}
                style={filled}
                onClick={() => onFinish("/admin/participants")}
              >
                Add participants <ArrowRight />
              </Button>
            </>
          ) : (
            <>
              <div
                className="flex items-center gap-1"
                aria-label={`Step ${index} of ${total}`}
              >
                {Array.from({ length: total }, (_, i) => (
                  <span
                    key={i}
                    className={cn(
                      "h-1.5 rounded-full transition-all duration-300",
                      i + 1 === index ? "w-4" : "w-1.5",
                      i + 1 > index && "bg-muted-foreground/25",
                    )}
                    // Each finished step keeps its own colour, so the dots fill up like a rainbow.
                    style={
                      i + 1 <= index
                        ? {
                            background: TOUR_COLORS[TOUR_STEPS[i + 1].color],
                            opacity: i + 1 === index ? 1 : 0.55,
                          }
                        : undefined
                    }
                  />
                ))}
              </div>
              <div className="flex gap-1.5">
                <Button
                  variant="ghost"
                  size="sm"
                  className="rounded-full"
                  onClick={onBack}
                  aria-label="Back"
                >
                  <ArrowLeft />
                </Button>
                {step.action === "click" ? (
                  // If the target can't be found, the person can still carry on.
                  <Button
                    variant="outline"
                    size="sm"
                    className={pill}
                    style={{ borderColor: accent, color: accent }}
                    onClick={() => {
                      const el = step.target
                        ? findTarget(step.target)
                        : undefined;
                      if (el) el.click();
                      else onNext();
                    }}
                  >
                    Show me
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    className={cn(pill, "hover:brightness-110")}
                    style={filled}
                    onClick={onNext}
                  >
                    Next <ArrowRight />
                  </Button>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/** A small burst of colour for the last step. */
function Confetti() {
  const colours = [...Object.values(TOUR_COLORS), "#FFCC00"];
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute top-8 left-10 motion-reduce:hidden"
    >
      <style>{`@keyframes tour-burst { from { transform: translate(0,0) rotate(0); opacity: 1 } to { transform: translate(var(--x), var(--y)) rotate(var(--r)); opacity: 0 } }`}</style>
      {Array.from({ length: 28 }, (_, i) => {
        const angle = (i / 28) * Math.PI * 2;
        const distance = 70 + (i % 4) * 25;
        return (
          <span
            key={i}
            className="absolute block size-2 rounded-[2px]"
            style={
              {
                background: colours[i % colours.length],
                "--x": `${Math.cos(angle) * distance}px`,
                "--y": `${Math.sin(angle) * distance - 30}px`,
                "--r": `${(i % 2 ? 1 : -1) * (180 + i * 20)}deg`,
                animation: `tour-burst 1100ms cubic-bezier(.15,.7,.3,1) ${i * 12}ms forwards`,
              } as React.CSSProperties
            }
          />
        );
      })}
    </div>
  );
}
