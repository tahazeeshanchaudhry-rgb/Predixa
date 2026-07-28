export function GradeBadge({ grade }) {
  const cls = { 'A+':'Ap', A:'A', B:'B', C:'C', D:'D', F:'F' }[grade] || 'C'
  return <span className={`grade-badge grade-${cls}`}>{grade}</span>
}

export function DecisionBadge({ decision }) {
  const styles = {
    'RESTOCK MORE':    { bg:'#022C22', color:'#10B981', border:'rgba(16,185,129,.25)' },
    'MAINTAIN':        { bg:'#1C1000', color:'#F59E0B', border:'rgba(245,158,11,.25)' },
    'OPTIMIZE':        { bg:'#0C1A2E', color:'#3B82F6', border:'rgba(59,130,246,.25)' },
    'STOP / DISCOUNT': { bg:'#200000', color:'#EF4444', border:'rgba(239,68,68,.25)' },
  }
  const s = styles[decision] || { bg:'#1E2530', color:'#94A3B8', border:'#1E2530' }
  return (
    <span className="decision-badge" style={{
      background: s.bg, color: s.color,
      borderColor: s.border,
    }}>
      {decision}
    </span>
  )
}

export function RiskBadge({ risk }) {
  const styles = {
    'HIGH RISK':   { color:'#EF4444', bg:'rgba(239,68,68,.1)',   dot:'#EF4444' },
    'MEDIUM RISK': { color:'#F59E0B', bg:'rgba(245,158,11,.1)',  dot:'#F59E0B' },
    'LOW RISK':    { color:'#10B981', bg:'rgba(16,185,129,.1)',  dot:'#10B981' },
  }
  const s = styles[risk] || { color:'#64748B', bg:'rgba(100,116,139,.1)', dot:'#64748B' }
  return (
    <span className="risk-badge" style={{ background: s.bg, color: s.color }}>
      <span className="risk-dot" style={{ background: s.dot }} />
      {risk}
    </span>
  )
}

export function PlanBadge({ plan }) {
  const styles = {
    free:    { color:'#F59E0B', bg:'#1C1000' },
    starter: { color:'#6366F1', bg:'#1E1B4B' },
    growth:  { color:'#10B981', bg:'#022C22' },
    pro:     { color:'#A78BFA', bg:'#1A1030' },
  }
  const s = styles[plan] || styles.free
  return (
    <span className="tag" style={{ background: s.bg, color: s.color,
                                    fontSize: 11, padding: '3px 12px' }}>
      {plan?.toUpperCase()}
    </span>
  )
}
