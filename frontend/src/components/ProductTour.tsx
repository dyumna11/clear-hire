import { useEffect, useState, useRef, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Check, Sparkles } from 'lucide-react'

export type TourPlacement = 'top' | 'bottom' | 'left' | 'right' | 'center'

export interface TourStep {
  id: string
  title: string
  description: string
  selector: string
  fallbackSelectors?: string[]
  nextHint?: string
  placement?: TourPlacement
  padding?: number
  waitTimeoutMs?: number
}

interface ProductTourProps {
  isOpen: boolean
  step: TourStep | null
  stepIndex: number
  totalSteps: number
  onAcknowledge: (stepIndex: number) => void
  onSkip: (stepIndex: number) => void
  darkMode?: boolean
}

interface TargetRect {
  top: number
  left: number
  width: number
  height: number
}

const SPOTLIGHT_RADIUS = 14
const VIEWPORT_MARGIN = 16
const TOOLTIP_GAP = 14
const DEFAULT_PADDING = 8
const MOBILE_BREAKPOINT = 640

function isElementVisible(el: Element | null): el is HTMLElement {
  if (!el || !(el instanceof HTMLElement)) return false
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0 || rect.height <= 0) return false
  const style = window.getComputedStyle(el)
  if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) {
    return false
  }
  return true
}

function findFirstVisible(selectors: string[]): HTMLElement | null {
  for (const selector of selectors) {
    if (!selector) continue
    const el = document.querySelector(selector)
    if (isElementVisible(el)) return el
  }
  return null
}

function waitForTarget(
  selectors: string[],
  timeoutMs: number,
  isCancelled: () => boolean
): Promise<HTMLElement | null> {
  return new Promise((resolve) => {
    const immediate = findFirstVisible(selectors)
    if (immediate) {
      resolve(immediate)
      return
    }

    let settled = false
    let rafId: number | null = null
    let timerId: ReturnType<typeof setTimeout> | null = null
    let observer: MutationObserver | null = null

    const finish = (el: HTMLElement | null) => {
      if (settled) return
      settled = true
      if (rafId !== null) cancelAnimationFrame(rafId)
      if (timerId !== null) clearTimeout(timerId)
      observer?.disconnect()
      resolve(el)
    }

    const check = () => {
      if (isCancelled()) {
        finish(null)
        return
      }
      const match = findFirstVisible(selectors)
      if (match) {
        finish(match)
        return
      }
      rafId = requestAnimationFrame(check)
    }

    observer = new MutationObserver(() => {
      if (isCancelled()) {
        finish(null)
        return
      }
      const match = findFirstVisible(selectors)
      if (match) finish(match)
    })

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class', 'style', 'data-tour'],
    })

    timerId = setTimeout(() => {
      finish(findFirstVisible(selectors))
    }, timeoutMs)

    rafId = requestAnimationFrame(check)
  })
}

function getTooltipPosition(
  target: TargetRect | null,
  tooltipWidth: number,
  tooltipHeight: number,
  preferred: TourPlacement = 'bottom',
  padding: number
): { top: number; left: number; placement: TourPlacement } {
  const vw = window.innerWidth
  const vh = window.innerHeight
  const isMobile = vw < MOBILE_BREAKPOINT

  // Centered fallback when there is no highlighted element
  if (!target || preferred === 'center') {
    return {
      top: Math.max(VIEWPORT_MARGIN, (vh - tooltipHeight) / 2),
      left: Math.max(VIEWPORT_MARGIN, (vw - tooltipWidth) / 2),
      placement: 'center',
    }
  }

  const paddedTop = Math.max(0, target.top - padding)
  const paddedLeft = Math.max(0, target.left - padding)
  const paddedRight = Math.min(vw, target.left + target.width + padding)
  const paddedBottom = Math.min(vh, target.top + target.height + padding)

  // On narrow mobile screens, dock cleanly above or below so it never covers the element or overflows
  if (isMobile) {
    const mobileMargin = 12
    const targetCenterY = target.top + target.height / 2
    const placeTop = targetCenterY > vh / 2
    const top = placeTop
      ? Math.max(mobileMargin, Math.min(paddedTop - tooltipHeight - 10, vh - tooltipHeight - mobileMargin))
      : Math.max(mobileMargin, Math.min(paddedBottom + 10, vh - tooltipHeight - mobileMargin))

    const spaceAbove = paddedTop - mobileMargin
    const spaceBelow = vh - paddedBottom - mobileMargin
    const finalTop =
      Math.max(spaceAbove, spaceBelow) < tooltipHeight + 8
        ? Math.max(mobileMargin, vh - tooltipHeight - mobileMargin)
        : top

    return {
      top: finalTop,
      left: mobileMargin,
      placement: placeTop ? 'top' : 'bottom',
    }
  }

  const spaceBottom = vh - paddedBottom - TOOLTIP_GAP - VIEWPORT_MARGIN
  const spaceTop = paddedTop - TOOLTIP_GAP - VIEWPORT_MARGIN
  const spaceRight = vw - paddedRight - TOOLTIP_GAP - VIEWPORT_MARGIN
  const spaceLeft = paddedLeft - TOOLTIP_GAP - VIEWPORT_MARGIN

  const canFit = (dir: TourPlacement): boolean => {
    if (dir === 'bottom') return spaceBottom >= tooltipHeight
    if (dir === 'top') return spaceTop >= tooltipHeight
    if (dir === 'right') return spaceRight >= tooltipWidth
    if (dir === 'left') return spaceLeft >= tooltipWidth
    return true
  }

  let chosen: TourPlacement = preferred
  if (!canFit(chosen)) {
    const candidates: Array<{ dir: TourPlacement; space: number; needed: number }> = [
      { dir: 'bottom', space: spaceBottom, needed: tooltipHeight },
      { dir: 'top', space: spaceTop, needed: tooltipHeight },
      { dir: 'right', space: spaceRight, needed: tooltipWidth },
      { dir: 'left', space: spaceLeft, needed: tooltipWidth },
    ]
    const fitting = candidates.filter((c) => c.space >= c.needed)
    if (fitting.length > 0) {
      fitting.sort((a, b) => b.space - a.space)
      chosen = fitting[0].dir
    } else {
      candidates.sort((a, b) => b.space / b.needed - a.space / a.needed)
      chosen = candidates[0].dir
    }
  }

  const clampX = (x: number) => Math.max(VIEWPORT_MARGIN, Math.min(x, vw - tooltipWidth - VIEWPORT_MARGIN))
  const clampY = (y: number) => Math.max(VIEWPORT_MARGIN, Math.min(y, vh - tooltipHeight - VIEWPORT_MARGIN))

  const targetCenterX = target.left + target.width / 2
  const targetCenterY = target.top + target.height / 2

  switch (chosen) {
    case 'top':
      return {
        top: clampY(paddedTop - tooltipHeight - TOOLTIP_GAP),
        left: clampX(targetCenterX - tooltipWidth / 2),
        placement: 'top',
      }
    case 'right':
      return {
        top: clampY(targetCenterY - tooltipHeight / 2),
        left: clampX(paddedRight + TOOLTIP_GAP),
        placement: 'right',
      }
    case 'left':
      return {
        top: clampY(targetCenterY - tooltipHeight / 2),
        left: clampX(paddedLeft - tooltipWidth - TOOLTIP_GAP),
        placement: 'left',
      }
    case 'bottom':
    default:
      return {
        top: clampY(paddedBottom + TOOLTIP_GAP),
        left: clampX(targetCenterX - tooltipWidth / 2),
        placement: 'bottom',
      }
  }
}

export default function ProductTour({
  isOpen,
  step,
  stepIndex,
  totalSteps,
  onAcknowledge,
  onSkip,
  darkMode = true,
}: ProductTourProps) {
  const isLast = stepIndex === totalSteps - 1

  const [isReady, setIsReady] = useState(false)
  const [targetRect, setTargetRect] = useState<TargetRect | null>(null)
  const [viewport, setViewport] = useState({ width: window.innerWidth, height: window.innerHeight })
  const [tooltipSize, setTooltipSize] = useState({ width: 360, height: 220 })

  const activeElementRef = useRef<HTMLElement | null>(null)
  const tooltipRef = useRef<HTMLDivElement | null>(null)
  const runIdRef = useRef(0)
  const stepRef = useRef<TourStep | null>(step)

  useEffect(() => {
    stepRef.current = step
  }, [step])

  const measureTarget = useCallback(() => {
    const el = activeElementRef.current
    if (!el || !document.body.contains(el) || !isElementVisible(el)) {
      return
    }
    const r = el.getBoundingClientRect()
    setTargetRect({
      top: r.top,
      left: r.left,
      width: r.width,
      height: r.height,
    })
  }, [])

  // Wait for the contextual target element to mount, scroll it into view, and spotlight it
  const stepId = step?.id ?? null
  useEffect(() => {
    const activeStep = stepRef.current
    if (!isOpen || !activeStep || !stepId) {
      activeElementRef.current = null
      setTargetRect(null)
      setIsReady(false)
      return
    }

    const currentRun = ++runIdRef.current
    const isCancelled = () => runIdRef.current !== currentRun

    let settleTimer: ReturnType<typeof setTimeout> | null = null
    let resizeObserver: ResizeObserver | null = null

    const locateTarget = async () => {
      setIsReady(false)
      setTargetRect(null)
      activeElementRef.current = null

      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
      if (isCancelled()) return

      const selectors = [activeStep.selector]
      if (activeStep.fallbackSelectors) selectors.push(...activeStep.fallbackSelectors)

      const el = await waitForTarget(selectors, activeStep.waitTimeoutMs ?? 1800, isCancelled)
      if (isCancelled()) return

      if (!el) {
        activeElementRef.current = null
        setTargetRect(null)
        setIsReady(true)
        return
      }

      activeElementRef.current = el

      const rectBeforeScroll = el.getBoundingClientRect()
      const needsScroll =
        rectBeforeScroll.top < 80 ||
        rectBeforeScroll.bottom > window.innerHeight - 40 ||
        rectBeforeScroll.left < 0 ||
        rectBeforeScroll.right > window.innerWidth

      if (needsScroll) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' })
      }

      const reveal = () => {
        if (isCancelled()) return
        measureTarget()
        setIsReady(true)

        if (typeof ResizeObserver !== 'undefined') {
          resizeObserver = new ResizeObserver(() => {
            if (!isCancelled()) measureTarget()
          })
          resizeObserver.observe(el)
        }
      }

      if (needsScroll) {
        settleTimer = setTimeout(reveal, 280)
      } else {
        reveal()
      }
    }

    locateTarget()

    return () => {
      if (settleTimer) clearTimeout(settleTimer)
      resizeObserver?.disconnect()
    }
  }, [isOpen, stepId, measureTarget])

  // Track viewport resize & capture-phase scrolling (handles dashboard inner scroll container)
  useEffect(() => {
    if (!isOpen) return

    let rafId: number | null = null
    const handleLayoutChange = () => {
      if (rafId !== null) return
      rafId = requestAnimationFrame(() => {
        rafId = null
        setViewport({ width: window.innerWidth, height: window.innerHeight })
        measureTarget()
      })
    }

    window.addEventListener('resize', handleLayoutChange)
    window.addEventListener('scroll', handleLayoutChange, true)

    return () => {
      if (rafId !== null) cancelAnimationFrame(rafId)
      window.removeEventListener('resize', handleLayoutChange)
      window.removeEventListener('scroll', handleLayoutChange, true)
    }
  }, [isOpen, measureTarget])

  // Measure rendered tooltip size for accurate collision-free placement
  useEffect(() => {
    if (!isOpen || !isReady || !tooltipRef.current) return
    const updateSize = () => {
      if (!tooltipRef.current) return
      const r = tooltipRef.current.getBoundingClientRect()
      if (r.width > 0 && r.height > 0) {
        setTooltipSize((prev) =>
          Math.abs(prev.width - r.width) > 1 || Math.abs(prev.height - r.height) > 1
            ? { width: r.width, height: r.height }
            : prev
        )
      }
    }
    updateSize()
    if (typeof ResizeObserver !== 'undefined') {
      const ro = new ResizeObserver(updateSize)
      ro.observe(tooltipRef.current)
      return () => ro.disconnect()
    }
  }, [isOpen, isReady, stepId, targetRect])

  // Escape skips the tour
  useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onSkip(stepIndex)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, stepIndex, onSkip])

  if (!isOpen || !step || !isReady) return null

  const padding = step.padding ?? DEFAULT_PADDING
  const isMobile = viewport.width < MOBILE_BREAKPOINT
  const computedTooltipWidth = isMobile ? viewport.width - 24 : Math.min(368, viewport.width - 32)

  const cutout = targetRect
    ? {
        x: Math.max(0, targetRect.left - padding),
        y: Math.max(0, targetRect.top - padding),
        width: Math.min(viewport.width - Math.max(0, targetRect.left - padding), targetRect.width + padding * 2),
        height: Math.min(viewport.height - Math.max(0, targetRect.top - padding), targetRect.height + padding * 2),
      }
    : null

  const position = getTooltipPosition(
    targetRect,
    computedTooltipWidth,
    tooltipSize.height,
    step.placement ?? 'bottom',
    padding
  )

  const overlayColor = darkMode ? 'rgba(9, 9, 11, 0.70)' : 'rgba(15, 23, 42, 0.54)'

  return createPortal(
    <div
      className="fixed inset-0 z-[9990] pointer-events-none"
      role="dialog"
      aria-modal="true"
      aria-label={`Onboarding tip ${stepIndex + 1} of ${totalSteps}: ${step.title}`}
    >
      {/* Subtle dimmed backdrop with SVG spotlight cutout */}
      <svg
        className="fixed inset-0 w-full h-full pointer-events-auto transition-opacity duration-200"
        width={viewport.width}
        height={viewport.height}
        viewBox={`0 0 ${viewport.width} ${viewport.height}`}
      >
        <defs>
          <mask id="clearhire-tour-spotlight-mask">
            <rect x="0" y="0" width={viewport.width} height={viewport.height} fill="white" />
            {cutout && (
              <motion.rect
                initial={false}
                animate={{
                  x: cutout.x,
                  y: cutout.y,
                  width: Math.max(0, cutout.width),
                  height: Math.max(0, cutout.height),
                }}
                transition={{ type: 'spring', stiffness: 320, damping: 32 }}
                rx={SPOTLIGHT_RADIUS}
                ry={SPOTLIGHT_RADIUS}
                fill="black"
              />
            )}
          </mask>
        </defs>
        <rect
          x="0"
          y="0"
          width={viewport.width}
          height={viewport.height}
          fill={overlayColor}
          mask="url(#clearhire-tour-spotlight-mask)"
        />
      </svg>

      {/* Glowing highlight ring around the spotlighted element */}
      <AnimatePresence>
        {cutout && (
          <motion.div
            key="tour-highlight-ring"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{
              opacity: 1,
              scale: 1,
              top: cutout.y,
              left: cutout.x,
              width: Math.max(0, cutout.width),
              height: Math.max(0, cutout.height),
            }}
            exit={{ opacity: 0 }}
            transition={{ type: 'spring', stiffness: 320, damping: 32 }}
            className="fixed pointer-events-none rounded-[14px] ring-2 ring-primary shadow-[0_0_0_4px_rgba(109,94,248,0.22),0_0_32px_rgba(109,94,248,0.35)]"
          />
        )}
      </AnimatePresence>

      {/* Contextual Floating Tooltip Card */}
      <AnimatePresence mode="wait">
        <motion.div
          ref={tooltipRef}
          key={step.id}
          initial={{ opacity: 0, y: 10, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -6, scale: 0.97 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
          style={{
            width: computedTooltipWidth,
            top: position.top,
            left: position.left,
          }}
          className="fixed pointer-events-auto rounded-2xl border border-gray-200/80 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-2xl shadow-black/25 dark:shadow-black/60 p-5 text-left"
        >
          {/* Header: progress pill & close */}
          <div className="flex items-center justify-between gap-2 mb-3">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-primary/10 border border-primary/20 text-[10px] font-bold text-primary uppercase tracking-wider">
              <Sparkles className="w-3 h-3" />
              Step {stepIndex + 1} of {totalSteps}
            </span>
            <button
              type="button"
              onClick={() => onSkip(stepIndex)}
              className="p-1 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors cursor-pointer"
              aria-label="Skip tour"
              title="Skip all tips (Esc)"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Title & explanation */}
          <div className="space-y-1.5 mb-3.5">
            <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white leading-snug">
              {step.title}
            </h3>
            <p className="text-xs sm:text-[13px] text-zinc-600 dark:text-zinc-300 leading-relaxed">
              {step.description}
            </p>
            {step.nextHint && (
              <p className="text-[11px] font-medium text-zinc-400 dark:text-zinc-500 pt-1">
                {step.nextHint}
              </p>
            )}
          </div>

          {/* Progress segments */}
          <div className="flex items-center gap-1.5 mb-4" aria-hidden="true">
            {Array.from({ length: totalSteps }).map((_, idx) => (
              <div
                key={idx}
                className={`h-1 flex-1 rounded-full transition-all duration-300 ${
                  idx <= stepIndex ? 'bg-primary' : 'bg-zinc-200 dark:bg-zinc-800'
                }`}
              />
            ))}
          </div>

          {/* Actions */}
          <div className="flex items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={() => onSkip(stepIndex)}
              className="text-xs font-semibold text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200 px-2 py-1.5 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors cursor-pointer"
            >
              Skip Tour
            </button>

            <button
              type="button"
              onClick={() => onAcknowledge(stepIndex)}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-white text-xs font-bold shadow-md transition-all cursor-pointer ${
                isLast
                  ? 'bg-accent hover:bg-accent-hover shadow-accent/20'
                  : 'bg-primary hover:bg-primary-hover shadow-primary/20'
              }`}
            >
              <Check className="w-3.5 h-3.5" />
              {isLast ? 'Finish' : 'Got it'}
            </button>
          </div>
        </motion.div>
      </AnimatePresence>
    </div>,
    document.body
  )
}
