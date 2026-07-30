import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { UploadCloud, FileText, Table, Clock, CheckCircle, XCircle, Loader } from 'lucide-react'
import { downloadFile, listJobs } from '../api.js'
import { useJob, useToast } from '../App.jsx'

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a   = document.createElement('a')
  a.href = url; a.download = filename
  document.body.appendChild(a); a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

function StatusBadge({ status }) {
  const cfg = {
    done:    { color:'#10B981', bg:'#022C22', icon:<CheckCircle size={11}/>, label:'Done' },
    running: { color:'#F59E0B', bg:'#1C1000', icon:<Loader size={11}/>,     label:'Running' },
    failed:  { color:'#EF4444', bg:'#200000', icon:<XCircle size={11}/>,    label:'Failed' },
    queued:  { color:'#3B82F6', bg:'#0C1A2E', icon:<Clock size={11}/>,      label:'Queued' },
  }[status] || { color:'#64748B', bg:'#1E2530', icon:null, label:status }

  return (
    <span style={{
      display:'inline-flex', alignItems:'center', gap:5,
      fontSize:11, fontWeight:600,
      color:cfg.color, background:cfg.bg,
      padding:'3px 10px', borderRadius:99,
      border:`1px solid ${cfg.color}33`,
    }}>
      {cfg.icon} {cfg.label}
    </span>
  )
}

export default function Downloads() {
  const { jobResult }  = useJob()
  const toast          = useToast()
  const navigate       = useNavigate()
  const [jobs,    setJobs]    = useState([])
  const [loading, setLoading] = useState({})
  const [jobsLoading, setJobsLoading] = useState(true)

  useEffect(() => {
    listJobs().then(({ ok, data }) => {
      if (ok && Array.isArray(data)) setJobs(data)
      setJobsLoading(false)
    })
  }, [])

  async function download(endpoint, jobId, filename) {
    const key = endpoint
    setLoading(p => ({ ...p, [key]: true }))
    toast('Preparing download…', 'info')
    const blob = await downloadFile(endpoint, jobId)
    setLoading(p => ({ ...p, [key]: false }))
    if (blob) {
      saveBlob(blob, filename)
      toast('Downloaded!', 'success')
    } else {
      toast('Download failed — file may not exist', 'error')
    }
  }

  const files = jobResult?.files || {}
  const hasResult = !!jobResult

  return (
    <div className="fade-up">
      <div className="page-title">Download Reports</div>
      <div className="page-sub">Generated reports ready for download</div>
      <hr className="gold-rule" />

      {/* Current result downloads */}
      {hasResult ? (
        <div className="mb-24">
          <div className="section-label mb-12">Latest Analysis</div>
          <div className="card" style={{ marginBottom:12 }}>
            <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', flexWrap:'wrap', gap:12 }}>
              <div style={{ display:'flex', alignItems:'center', gap:14 }}>
                <div style={{
                  width:44, height:44,
                  background:'rgba(239,68,68,.1)', borderRadius:10,
                  display:'flex', alignItems:'center', justifyContent:'center',
                }}>
                  <FileText size={20} color="#EF4444" />
                </div>
                <div>
                  <div style={{ fontSize:14, fontWeight:600, color:'#E2E8F0' }}>PDF Report</div>
                  <div style={{ fontSize:11, color:'#475569', marginTop:2, fontFamily:'DM Mono,monospace' }}>
                    {files.pdf?.split('/').pop() || 'report.pdf'}
                  </div>
                </div>
              </div>
              <button
                className="btn btn-primary btn-sm"
                disabled={!files.pdf || loading['/download/pdf']}
                onClick={() => download('/download/pdf', jobResult.job_id, files.pdf?.split('/').pop() || 'report.pdf')}
              >
                {loading['/download/pdf'] ? '⏳ Downloading…' : '⬇ Download PDF'}
              </button>
            </div>
          </div>

          <div className="card">
            <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', flexWrap:'wrap', gap:12 }}>
              <div style={{ display:'flex', alignItems:'center', gap:14 }}>
                <div style={{
                  width:44, height:44,
                  background:'rgba(16,185,129,.1)', borderRadius:10,
                  display:'flex', alignItems:'center', justifyContent:'center',
                }}>
                  <Table size={20} color="#10B981" />
                </div>
                <div>
                  <div style={{ fontSize:14, fontWeight:600, color:'#E2E8F0' }}>Excel Report</div>
                  <div style={{ fontSize:11, color:'#475569', marginTop:2, fontFamily:'DM Mono,monospace' }}>
                    {files.excel?.split('/').pop() || 'report.xlsx'}
                  </div>
                </div>
              </div>
              <button
                className="btn btn-primary btn-sm"
                disabled={!files.excel || loading['/download/excel']}
                onClick={() => download('/download/excel', jobResult.job_id, files.excel?.split('/').pop() || 'report.xlsx')}
              >
                {loading['/download/excel'] ? '⏳ Downloading…' : '⬇ Download Excel'}
              </button>
            </div>
          </div>

          {/* Summary strip */}
          <div style={{
            display:'grid', gridTemplateColumns:'repeat(3,1fr)', gap:12, marginTop:16,
          }}>
            {[
              ['Products',  jobResult.products_analyzed ?? '—', '📦'],
              ['Completed', jobResult.timestamp?.slice(0,10) ?? '—', '📅'],
              ['Job ID',    jobResult.job_id ?? '—', '🔑'],
            ].map(([l,v,icon]) => (
              <div key={l} className="card-raised" style={{ textAlign:'center' }}>
                <div style={{ fontSize:20, marginBottom:6 }}>{icon}</div>
                <div style={{ fontSize:10, color:'#475569', textTransform:'uppercase',
                               letterSpacing:'.08em', marginBottom:4 }}>{l}</div>
                <div style={{ fontSize:13, fontWeight:600, color:'#E2E8F0',
                               fontFamily:'DM Mono,monospace' }}>{v}</div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="card mb-24" style={{ textAlign:'center', padding:'36px 24px' }}>
          <div style={{ fontSize:36, marginBottom:12 }}>📂</div>
          <div style={{ fontSize:15, fontWeight:600, color:'#E2E8F0', marginBottom:6 }}>
            No reports yet
          </div>
          <div style={{ fontSize:13, color:'#475569', marginBottom:20 }}>
            Run an analysis to generate your PDF and Excel reports
          </div>
          <button className="btn btn-primary" onClick={() => navigate('/upload')}>
            <UploadCloud size={15} /> New Analysis
          </button>
        </div>
      )}

      {/* Job history */}
      <div className="section-label mb-12">
        <Clock size={11} style={{ display:'inline', marginRight:5 }} />
        Job History
      </div>
      <div className="card" style={{ padding:0, overflow:'hidden' }}>
        {jobsLoading ? (
          <div style={{ padding:24, textAlign:'center', color:'#334155', fontSize:13 }}>
            Loading history…
          </div>
        ) : jobs.length > 0 ? (
          <table className="data-table">
            <thead>
              <tr>
                <th>Job ID</th>
                <th>Client</th>
                <th>Date</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job, i) => (
                <tr key={i}>
                  <td>
                    <span style={{ fontFamily:'DM Mono,monospace', fontSize:12, color:'#64748B' }}>
                      {job.id}
                    </span>
                  </td>
                  <td style={{ fontWeight:500 }}>{job.client || '—'}</td>
                  <td style={{ color:'#64748B' }}>{job.created_at?.slice(0,10) || '—'}</td>
                  <td><StatusBadge status={job.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div style={{ padding:24, textAlign:'center', color:'#334155', fontSize:13 }}>
            No job history found
          </div>
        )}
      </div>

      {/* Help section */}
      <div className="card mt-16" style={{
        background:'rgba(245,158,11,.04)',
        border:'1px solid rgba(245,158,11,.12)',
      }}>
        <div style={{ fontSize:12, fontWeight:600, color:'#92400E', marginBottom:10 }}>
          📋 What's in the reports
        </div>
        <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:8 }}>
          {[
            ['📊 Excel',   'Per-product forecast, accuracy metrics, decisions, reorder quantities — colour-coded'],
            ['📄 PDF',     'Full report with charts, SHAP explanations, price elasticity analysis, AI insights'],
          ].map(([title, desc]) => (
            <div key={title} style={{
              background:'#0D1117', border:'1px solid #1E2530',
              borderRadius:8, padding:'10px 14px',
            }}>
              <div style={{ fontSize:13, fontWeight:600, color:'#E2E8F0', marginBottom:4 }}>
                {title}
              </div>
              <div style={{ fontSize:11, color:'#475569', lineHeight:1.5 }}>{desc}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
