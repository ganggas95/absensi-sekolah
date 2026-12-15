import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { SubjectInputProgress } from "../../types";

type PopoverPosition = {
  left: number;
  top?: number;
  bottom?: number;
  maxHeight: number;
};

const POPOVER_WIDTH = 280;
const VIEWPORT_GUTTER = 8;
const POPOVER_GAP = 8;

type Props = {
  progress: SubjectInputProgress;
  studentName: string;
};

export default function SubjectProgressCell({ progress, studentName }: Props) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState<PopoverPosition | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);
  const pinnedRef = useRef(false);
  const suppressFocusOpenRef = useRef(false);
  const tooltipId = useId();

  const complete = progress.total > 0 && progress.missing_subjects.length === 0;

  function openPopover(pin = false) {
    if (pin) pinnedRef.current = true;
    setOpen(true);
  }

  function closePopover() {
    pinnedRef.current = false;
    setOpen(false);
  }

  function hideIfUnpinned() {
    if (
      !pinnedRef.current &&
      document.activeElement !== triggerRef.current
    ) {
      setOpen(false);
    }
  }

  function handleTriggerFocus() {
    if (!suppressFocusOpenRef.current) openPopover();
  }

  useEffect(() => {
    if (!open) return;

    function handlePointerDown(event: PointerEvent) {
      const target = event.target as Node;
      if (
        triggerRef.current?.contains(target) ||
        popoverRef.current?.contains(target)
      ) {
        return;
      }
      closePopover();
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      closePopover();
      suppressFocusOpenRef.current = true;
      triggerRef.current?.focus();
      suppressFocusOpenRef.current = false;
    }

    function handleScroll(event: Event) {
      if (
        event.target instanceof Node &&
        popoverRef.current?.contains(event.target)
      ) {
        return;
      }
      closePopover();
    }

    function handleResize() {
      closePopover();
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("scroll", handleScroll, true);
    window.addEventListener("resize", handleResize);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("scroll", handleScroll, true);
      window.removeEventListener("resize", handleResize);
    };
  }, [open]);

  useLayoutEffect(() => {
    if (!open || !triggerRef.current) return;
    const trigger = triggerRef.current.getBoundingClientRect();
    const width = Math.min(POPOVER_WIDTH, window.innerWidth - 2 * VIEWPORT_GUTTER);
    const left = Math.min(
      Math.max(
        trigger.left + trigger.width / 2 - width / 2,
        VIEWPORT_GUTTER,
      ),
      window.innerWidth - width - VIEWPORT_GUTTER,
    );
    const estimatedPopoverHeight = 180;
    const spaceBelow = window.innerHeight - trigger.bottom - POPOVER_GAP;
    const openAbove =
      spaceBelow < estimatedPopoverHeight && trigger.top > spaceBelow;
    const maxHeight = Math.min(
      260,
      Math.max(
        0,
        openAbove
          ? trigger.top - POPOVER_GAP - VIEWPORT_GUTTER
          : window.innerHeight - trigger.bottom - POPOVER_GAP - VIEWPORT_GUTTER,
      ),
    );
    setPosition(
      openAbove
        ? {
            left,
            bottom: window.innerHeight - trigger.top + POPOVER_GAP,
            maxHeight,
          }
        : {
            left,
            top: trigger.bottom + POPOVER_GAP,
            maxHeight,
          },
    );
  }, [open]);

  const percentage =
    progress.percentage === null ? "—" : `${progress.percentage}%`;

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        className="subject-progress-trigger"
        aria-label={`Progres nilai ${studentName}: ${percentage}, ${progress.completed} dari ${progress.total} mapel sudah dinilai`}
        aria-expanded={open}
        aria-controls={open ? tooltipId : undefined}
        aria-describedby={open ? tooltipId : undefined}
        onMouseEnter={() => openPopover()}
        onMouseLeave={hideIfUnpinned}
        onFocus={handleTriggerFocus}
        onBlur={hideIfUnpinned}
        onClick={() =>
          pinnedRef.current ? closePopover() : openPopover(true)
        }
      >
        <span className="subject-progress-summary">
          <strong>{percentage}</strong>
          {progress.total > 0 && (
            <span className="subject-progress-fraction">
              {progress.completed}/{progress.total}
            </span>
          )}
        </span>
        <span className="subject-progress-track" aria-hidden="true">
          <span
            className={`subject-progress-fill${complete ? " complete" : ""}`}
            style={{ width: `${progress.percentage ?? 0}%` }}
          />
        </span>
      </button>
      {open &&
        position &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            ref={popoverRef}
            id={tooltipId}
            role="tooltip"
            className="subject-progress-popover"
            style={{
              left: position.left,
              top: position.top,
              bottom: position.bottom,
              maxHeight: position.maxHeight,
              width: Math.min(
                POPOVER_WIDTH,
                window.innerWidth - 2 * VIEWPORT_GUTTER,
              ),
            }}
          >
            <strong>
              {progress.total === 0
                ? "Belum ada mapel terjadwal"
                : complete
                  ? "Nilai rapor lengkap"
                  : "Nilai belum diinput"}
            </strong>
            {progress.total === 0 ? (
              <p>
                Belum ada mapel terjadwal atau mapel yang tercatat pada rapor
                siswa ini.
              </p>
            ) : complete ? (
              <p>
                Semua {progress.total} mapel sudah memiliki nilai akhir.
              </p>
            ) : (
              <>
                <p>
                  {progress.missing_subjects.length} dari {progress.total}{" "}
                  mapel belum diinput.
                </p>
                <ul>
                  {progress.missing_subjects.map((subject) => (
                    <li key={subject}>{subject}</li>
                  ))}
                </ul>
              </>
            )}
          </div>,
          document.body,
        )}
    </>
  );
}
