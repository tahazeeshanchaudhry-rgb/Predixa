export default function MetricCard({ label, value, suffix = '', color, icon }) {
  return (
    <div className="metric-card fade-up">
      {icon && (
        <div style={{ fontSize: 20, marginBottom: 8 }}>{icon}</div>
      )}
      <div className="metric-label">{label}</div>
      <div className="metric-value" style={color ? { color } : {}}>
        {value ?? '—'}
        {suffix && <span className="metric-suffix">{suffix}</span>}
      </div>
    </div>
  )
}
