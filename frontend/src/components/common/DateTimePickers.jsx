import { useEffect, useMemo, useRef, useState } from 'react'
import { Calendar, ChevronLeft, ChevronRight, Clock3, X } from 'lucide-react'

const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]
const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']
const CLOCK_HOURS = [12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
const CLOCK_MINUTES = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]

function pad2(num) {
  return String(num).padStart(2, '0')
}

export function formatLocalDateKey(dateObj) {
  return `${dateObj.getFullYear()}-${pad2(dateObj.getMonth() + 1)}-${pad2(dateObj.getDate())}`
}

export function formatReadableDate(dateStr) {
  if (!dateStr) return ''
  const [y, m, d] = dateStr.split('-').map(Number)
  if (!y || !m || !d) return dateStr
  const dt = new Date(y, m - 1, d)
  return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export function formatReadableTime(timeStr) {
  if (!timeStr) return ''
  const [hh, mm] = timeStr.split(':').map(Number)
  if (!Number.isInteger(hh) || !Number.isInteger(mm)) return timeStr
  const period = hh >= 12 ? 'PM' : 'AM'
  const hour12 = hh % 12 === 0 ? 12 : hh % 12
  return `${pad2(hour12)}:${pad2(mm)} ${period}`
}

function parse24Hour(timeStr) {
  if (!timeStr || !timeStr.includes(':')) {
    const now = new Date()
    const hh = now.getHours()
    return {
      hour12: hh % 12 === 0 ? 12 : hh % 12,
      minute: Math.floor(now.getMinutes() / 5) * 5,
      period: hh >= 12 ? 'PM' : 'AM',
    }
  }
  const [hh, mm] = timeStr.split(':').map(Number)
  const safeH = Number.isInteger(hh) ? Math.max(0, Math.min(23, hh)) : 9
  const safeM = Number.isInteger(mm) ? Math.max(0, Math.min(59, mm)) : 0
  return {
    hour12: safeH % 12 === 0 ? 12 : safeH % 12,
    minute: safeM,
    period: safeH >= 12 ? 'PM' : 'AM',
  }
}

function to24HourString(hour12, minute, period) {
  let hh = hour12 % 12
  if (period === 'PM') hh += 12
  return `${pad2(hh)}:${pad2(minute)}`
}

export function DatePickerDropdown({
  value,
  onChange,
  disabled = false,
  placeholder = 'Date (optional)',
  ariaLabel = 'Departure date (optional)',
}) {
  const [isOpen, setIsOpen] = useState(false)
  const [viewMonth, setViewMonth] = useState(() => {
    if (value) {
      const [y, m] = value.split('-').map(Number)
      if (y && m) return new Date(y, m - 1, 1)
    }
    const now = new Date()
    return new Date(now.getFullYear(), now.getMonth(), 1)
  })
  const containerRef = useRef(null)

  useEffect(() => {
    function handleOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  const todayKey = formatLocalDateKey(new Date())

  const calendarCells = useMemo(() => {
    const year = viewMonth.getFullYear()
    const month = viewMonth.getMonth()
    const firstWeekday = new Date(year, month, 1).getDay()
    const daysInMonth = new Date(year, month + 1, 0).getDate()
    const cells = []
    for (let i = 0; i < firstWeekday; i += 1) {
      cells.push(null)
    }
    for (let day = 1; day <= daysInMonth; day += 1) {
      cells.push(`${year}-${pad2(month + 1)}-${pad2(day)}`)
    }
    return cells
  }, [viewMonth])

  function pickDate(dateKey) {
    onChange(dateKey)
    setIsOpen(false)
  }

  return (
    <div className="dt-dropdown" ref={containerRef}>
      <div className="dt-trigger-wrap">
        <button
          type="button"
          className={`dt-trigger${value ? ' has-value' : ''}`}
          onClick={() => setIsOpen((open) => !open)}
          disabled={disabled}
          aria-label={ariaLabel}
          aria-expanded={isOpen}
        >
          <Calendar size={14} />
          <span>{value ? formatReadableDate(value) : placeholder}</span>
        </button>
        {value && !disabled && (
          <button
            type="button"
            className="dt-clear-btn"
            aria-label="Clear date"
            onClick={() => onChange('')}
          >
            <X size={12} />
          </button>
        )}
      </div>

      {isOpen && (
        <div className="dt-popover calendar-popover" role="dialog" aria-label="Calendar">
          <div className="calendar-header">
            <button
              type="button"
              className="calendar-nav-btn"
              aria-label="Previous month"
              onClick={() => setViewMonth((d) => new Date(d.getFullYear(), d.getMonth() - 1, 1))}
            >
              <ChevronLeft size={14} />
            </button>
            <strong>{MONTHS[viewMonth.getMonth()]} {viewMonth.getFullYear()}</strong>
            <button
              type="button"
              className="calendar-nav-btn"
              aria-label="Next month"
              onClick={() => setViewMonth((d) => new Date(d.getFullYear(), d.getMonth() + 1, 1))}
            >
              <ChevronRight size={14} />
            </button>
          </div>

          <div className="calendar-weekdays">
            {WEEKDAYS.map((wd) => (
              <span key={wd}>{wd}</span>
            ))}
          </div>

          <div className="calendar-grid">
            {calendarCells.map((cellKey, idx) => (
              cellKey ? (
                <button
                  key={cellKey}
                  type="button"
                  className={`calendar-day${cellKey === value ? ' selected' : ''}${cellKey === todayKey ? ' today' : ''}`}
                  onClick={() => pickDate(cellKey)}
                >
                  {Number(cellKey.slice(-2))}
                </button>
              ) : (
                <span key={`empty-${idx}`} className="calendar-day empty" />
              )
            ))}
          </div>

          <div className="dt-quick-actions">
            <button
              type="button"
              onClick={() => pickDate(formatLocalDateKey(new Date()))}
            >
              Today
            </button>
            <button
              type="button"
              onClick={() => {
                const tomorrow = new Date()
                tomorrow.setDate(tomorrow.getDate() + 1)
                pickDate(formatLocalDateKey(tomorrow))
              }}
            >
              Tomorrow
            </button>
            <button
              type="button"
              onClick={() => pickDate('')}
            >
              Clear
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export function TimePickerDropdown({
  value,
  onChange,
  disabled = false,
  placeholder = 'Time (optional)',
  ariaLabel = 'Departure time (optional)',
}) {
  const [isOpen, setIsOpen] = useState(false)
  const [dialMode, setDialMode] = useState('hour')
  const containerRef = useRef(null)

  const parsed = useMemo(() => parse24Hour(value), [value])

  useEffect(() => {
    function handleOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  function updateParts(nextHour12, nextMinute, nextPeriod) {
    onChange(to24HourString(nextHour12, nextMinute, nextPeriod))
  }

  const activeItems = dialMode === 'hour' ? CLOCK_HOURS : CLOCK_MINUTES
  const handAngleDeg =
    dialMode === 'hour'
      ? (parsed.hour12 % 12) * 30
      : parsed.minute * 6

  return (
    <div className="dt-dropdown" ref={containerRef}>
      <div className="dt-trigger-wrap">
        <button
          type="button"
          className={`dt-trigger${value ? ' has-value' : ''}`}
          onClick={() => {
            setDialMode('hour')
            setIsOpen((open) => !open)
          }}
          disabled={disabled}
          aria-label={ariaLabel}
          aria-expanded={isOpen}
        >
          <Clock3 size={14} />
          <span>{value ? formatReadableTime(value) : placeholder}</span>
        </button>
        {value && !disabled && (
          <button
            type="button"
            className="dt-clear-btn"
            aria-label="Clear time"
            onClick={() => onChange('')}
          >
            <X size={12} />
          </button>
        )}
      </div>

      {isOpen && (
        <div className="dt-popover clock-popover" role="dialog" aria-label="Clock">
          <div className="clock-top-readout">
            <div className="clock-digits">
              <button
                type="button"
                className={dialMode === 'hour' ? 'active' : ''}
                onClick={() => setDialMode('hour')}
              >
                {pad2(parsed.hour12)}
              </button>
              <span>:</span>
              <button
                type="button"
                className={dialMode === 'minute' ? 'active' : ''}
                onClick={() => setDialMode('minute')}
              >
                {pad2(parsed.minute)}
              </button>
            </div>
            <div className="clock-ampm">
              <button
                type="button"
                className={parsed.period === 'AM' ? 'active' : ''}
                onClick={() => updateParts(parsed.hour12, parsed.minute, 'AM')}
              >
                AM
              </button>
              <button
                type="button"
                className={parsed.period === 'PM' ? 'active' : ''}
                onClick={() => updateParts(parsed.hour12, parsed.minute, 'PM')}
              >
                PM
              </button>
            </div>
          </div>

          <div className="clock-face" aria-label={dialMode === 'hour' ? 'Select hour' : 'Select minute'}>
            <div
              className="clock-hand"
              style={{ transform: `rotate(${handAngleDeg}deg)` }}
            />
            <span className="clock-center-dot" />
            {activeItems.map((num, idx) => {
              const angleRad = ((idx * 30) - 90) * (Math.PI / 180)
              const radius = 64
              const x = 82 + radius * Math.cos(angleRad)
              const y = 82 + radius * Math.sin(angleRad)
              const isSelected = dialMode === 'hour' ? parsed.hour12 === num : parsed.minute === num
              return (
                <button
                  key={`${dialMode}-${num}`}
                  type="button"
                  className={`clock-dial-btn${isSelected ? ' selected' : ''}`}
                  style={{ left: `${x}px`, top: `${y}px` }}
                  onClick={() => {
                    if (dialMode === 'hour') {
                      updateParts(num, parsed.minute, parsed.period)
                      setDialMode('minute')
                    } else {
                      updateParts(parsed.hour12, num, parsed.period)
                      setIsOpen(false)
                    }
                  }}
                >
                  {dialMode === 'minute' ? pad2(num) : num}
                </button>
              )
            })}
          </div>

          <div className="dt-quick-actions">
            <button
              type="button"
              onClick={() => {
                const now = new Date()
                onChange(`${pad2(now.getHours())}:${pad2(now.getMinutes())}`)
                setIsOpen(false)
              }}
            >
              Now
            </button>
            <button
              type="button"
              onClick={() => {
                onChange('08:00')
                setIsOpen(false)
              }}
            >
              8:00 AM
            </button>
            <button
              type="button"
              onClick={() => {
                onChange('18:00')
                setIsOpen(false)
              }}
            >
              6:00 PM
            </button>
            <button
              type="button"
              onClick={() => {
                onChange('')
                setIsOpen(false)
              }}
            >
              Clear
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
