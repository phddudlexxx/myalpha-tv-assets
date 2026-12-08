type Props = {
  label: string
  level: number
  muted?: boolean
}

export function LevelMeter({ label, level, muted }: Props) {
  const pct = Math.round(Math.min(1, Math.max(0, level)) * 100)
  return (
    <div className={`meter ${muted ? 'meter--muted' : ''}`}>
      <div className="meter__label">
        <span>{label}</span>
        <span className="meter__pct">{pct}%</span>
      </div>
      <div className="meter__track" aria-hidden>
        <div className="meter__fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
