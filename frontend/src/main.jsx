import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BadgeCheck, Banknote, CalendarClock,
  ChartNoAxesCombined, Check, ClipboardList, Clock3, Copy, Database,
  FileText, Filter, Fingerprint, LayoutDashboard, ListChecks, ReceiptText, Search, Send,
  ShieldCheck, Sparkles, TriangleAlert, X, ChevronDown,
} from 'lucide-react'
import './styles.css'
import arisLogo from './aris-logo.svg'

const scenarios = [
  { id: 'jeddah', icon: CalendarClock, title: 'Jeddah Payment Optimization', detail: 'Optimize early payments', prompt: 'Optimize early payments in Jeddah.' },
  { id: 'discounts', icon: BadgeCheck, title: 'Missed Discount Recovery', detail: 'Identify recovery opportunities', prompt: 'Identify opportunities to recover missed supplier discounts.' },
  { id: 'eastern', icon: Search, title: 'Eastern Tools Invoice Investigation', detail: 'Investigate recurring price blocks', prompt: 'Investigate invoice price variance for Eastern Tools & Spares.' },
]

const navigation = [
  ['Overview', LayoutDashboard], ['Invoice explorer', ReceiptText], ['Governance', ShieldCheck],
]
const number = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
const sar = value => `SAR ${number.format(value)}`
const millions = value => `${(value / 1e6).toFixed(2)}M`
const percent = value => `${value.toFixed(2)}%`
const dateTime = value => value ? new Date(value.replace(' ', 'T') + 'Z').toLocaleString() : '—'

async function api(path, body) {
  const response = await fetch('/api/' + path, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the required fields and try again.')
  return data
}

function Tag({ children, tone = 'standard' }) {
  return <span className={`tag ${tone}`}>{children}</span>
}

function Hero({ data, onExplore }) {
  const v = data.verified
  const primary = [
    ['Total spend', millions(v.total_spend_sar), 'SAR across all purchase orders', Banknote],
    ['Early payments', millions(v.early_7d_sar), 'SAR paid at least seven days early', CalendarClock],
    ['Missed discounts', number.format(v.missed_discounts_sar), 'SAR in missed discounts', BadgeCheck, 'attention'],
    ['After-the-fact spend', millions(v.after_the_fact_sar), 'SAR in noncompliant spend', TriangleAlert, 'attention'],
  ]
  const secondary = [
    ['Purchase orders', number.format(v.purchase_orders), 'Total cases in scope', ClipboardList],
    ['Compliant spend', percent(v.compliant_spend_pct), 'Share of total PO spend', ShieldCheck],
    ['First-time-right', percent(v.first_time_right_pct), 'Purchase orders', BadgeCheck],
    ['Duplicate exposure', millions(v.duplicate_exposure_sar), 'SAR in potential duplicates', Copy, 'attention'],
    ['Late payment rate', percent(v.late_payment_pct), 'Invoices paid after due date', Clock3, 'attention'],
    ['Invoice block rate', percent(v.invoice_block_pct), 'Share of invoices blocked', Fingerprint, 'attention'],
  ]
  const metricCards = metrics => (
      <div className="metrics-grid">
        {metrics.map(([label, value, detail, Icon, tone]) =>
          <article className="metric card" key={label}>
            <div className="metric-label"><span className={`icon-box ${tone || ''}`}><Icon size={17} /></span>{label}</div>
            <strong>{value}</strong>
            <span className="muted metric-detail">{detail}</span>
          </article>)}
      </div>
  )
  const missedShare = percent(100 - v.discount_capture_pct)
  return <>
    <div className="page-heading">
      <div className="context"><span className="context-mark" /> PROCURE-TO-PAY CASE STUDY</div>
      <h1>AP Intelligence Overview</h1>
      <p>Independent case-study prototype</p>
    </div>
    <section aria-labelledby="performance-title">
      <div className="section-heading">
        <h2 id="performance-title">Performance snapshot</h2>
        <Tag tone="verified"><BadgeCheck size={13} /> Verified ARIS aggregates</Tag>
      </div>
      {metricCards(primary)}
    </section>
    <div className="chart-grid">
      <section className="card chart">
        <div className="chart-title"><div><h2>Early payment exposure</h2><p>Payments at least 7 days before due</p></div><span className="icon-box"><Activity size={17} /></span></div>
        <div className="chart-total">{millions(v.early_7d_sar)} <span>SAR</span></div>
        <div className="stacked-bar" role="img" aria-label={`${sar(v.jeddah_early_sar)} in Jeddah and ${sar(v.early_7d_sar - v.jeddah_early_sar)} at other sites`}>
          <div style={{ width: `${v.jeddah_early_sar / v.early_7d_sar * 100}%` }} />
          <div className="other" />
        </div>
        <div className="legend"><span><i className="dot green-dot" /> Jeddah</span><strong>{sar(v.jeddah_early_sar)}</strong></div>
        <div className="legend"><span><i className="dot pink-dot" /> Other sites</span><strong>{sar(v.early_7d_sar - v.jeddah_early_sar)}</strong></div>
        <div className="chart-note"><ArrowDownRight size={16} /><span><b>{millions(v.jeddah_nondiscount_sar)} SAR</b> of Jeddah’s early payments used non-discount terms.</span></div>
      </section>
      <section className="card chart">
        <div className="chart-title"><div><h2>Early-payment discounts</h2><p>Capture across {v.discount_eligible_pos} eligible POs</p></div><span className="icon-box"><ChartNoAxesCombined size={17} /></span></div>
        <div className="discount-content">
          <div className="donut" style={{ '--capture': percent(v.discount_capture_pct) }}
            role="img" aria-label={`${percent(v.discount_capture_pct)} captured and ${missedShare} not captured`}>
            <div><b>{percent(v.discount_capture_pct)}</b><span>Captured</span></div>
          </div>
          <div className="discount-breakdown">
            <div className="legend"><span><i className="dot green-dot" /> Captured</span><strong>{percent(v.discount_capture_pct)}</strong></div>
            <div className="legend"><span><i className="dot pink-dot" /> Missed (not captured)</span><strong>{missedShare}</strong></div>
            <small>Missed share = 100% less the capture rate.</small>
          </div>
        </div>
        <button className="text-button chart-link" onClick={() => onExplore(scenarios[1])}>Analyze discounts <ArrowRight size={15} /></button>
      </section>
    </div>
    <details className="card detail-panel">
      <summary>Detailed analysis <ChevronDown size={18} /></summary>
      {metricCards(secondary)}
    <section className="supplier-card">
      <div className="chart-title"><div><h2>Supplier watchlist</h2><p>Verified case-study supplier metrics</p></div><Tag tone="verified">Verified aggregate</Tag></div>
      <div className="table-scroll"><table>
        <thead><tr><th>Supplier</th><th>Purchase orders</th><th>Price variances</th><th>Avg. resolution</th><th>Analysis</th></tr></thead>
        <tbody><tr><td><strong>Eastern Tools &amp; Spares</strong></td><td>{v.eastern_pos}</td><td>{v.eastern_price_cases}</td>
          <td>{v.eastern_resolution_days} days</td><td><button className="text-button" onClick={() => onExplore(scenarios[2])}>Investigate <ArrowUpRight size={14} /></button></td></tr></tbody>
      </table></div>
    </section>
    </details>
    <footer><Database size={14} /> Verified figures supplied in the Rimal case study. Simulated invoice data is available in Invoice explorer.</footer>
  </>
}

function InvoiceExplorer({ data }) {
  const [city, setCity] = useState('')
  const [status, setStatus] = useState('')
  const [query, setQuery] = useState('')
  const rows = data.sample.filter(row => (!city || row.city === city) && (!status || row.status === status)
    && [row.id, row.supplier, row.reference].some(value => value.toLowerCase().includes(query.trim().toLowerCase())))
  return <>
    <div className="page-heading">
      <div className="context"><span className="context-mark" /> PROCURE-TO-PAY CASE STUDY</div>
      <h1>Invoice explorer</h1>
      <p>Inspect the synthetic invoice records used by the Python tools.</p>
    </div>
    <section className="card invoice-list">
      <div className="chart-title"><div><h2>Demonstration invoices</h2><p>Simulation date {data.as_of}</p></div><Tag>Synthetic data</Tag></div>
      <div className="filters">
        <label className="search-label"><Search size={16} /><input aria-label="Search invoices" value={query} onChange={e => setQuery(e.target.value)} placeholder="Invoice or supplier" /></label>
        <label><Filter size={15} /><select aria-label="City" value={city} onChange={e => setCity(e.target.value)}>
          <option value="">All cities</option>{[...new Set(data.sample.map(row => row.city))].sort().map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label><select aria-label="Invoice status" value={status} onChange={e => setStatus(e.target.value)}>
          <option value="">All statuses</option>{[...new Set(data.sample.map(row => row.status))].sort().map(value => <option key={value}>{value}</option>)}
        </select></label>
      </div>
      <div className="table-scroll">
        <table><thead><tr><th>Invoice / reference</th><th>Supplier</th><th>Invoice total</th><th>Due</th><th>Status</th></tr></thead>
          <tbody>{rows.map(row => <tr key={row.id}><td><strong>{row.id}</strong><small>{row.reference}</small></td>
            <td>{row.supplier}<small>{row.city}</small></td><td>{sar(row.invoice_price * row.quantity)}</td>
            <td>{row.due}</td><td><Tag tone={row.status === 'Paid' ? 'verified' : row.status === 'Open' ? 'standard' : 'attention'}>{row.status}</Tag></td></tr>)}</tbody>
        </table>
      </div>
      {!rows.length && <div className="empty">No invoices match these filters.</div>}
      <div className="table-summary">{rows.length} of {data.sample.length} synthetic invoices</div>
    </section>
  </>
}

function EvidenceTable({ rows }) {
  const columns = Object.keys(rows[0] || {}).filter(column => column !== 'amount_sar')
  if (!columns.length) return null
  return <div className="table-scroll evidence-table">
    <table><thead><tr>{columns.map(key => <th key={key}>{key.replaceAll('_', ' ')}</th>)}</tr></thead>
      <tbody>{rows.map((row, index) => <tr key={index}>{columns.map(key => <td key={key}>{row[key]}</td>)}</tr>)}</tbody>
    </table>
  </div>
}

function Governance({ data, refresh }) {
  const [review, setReview] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const dialog = useRef(null)
  useEffect(() => {
    if (review && !dialog.current.open) dialog.current.showModal()
  }, [review])

  async function resolve(event, id) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const reviewer = fields.get('reviewer').trim()
    const note = fields.get('note').trim()
    const confirmed = fields.get('confirmed') === 'on'
    const invalid = reviewer.length < 2 ? ['reviewer', 'Enter at least 2 characters for the reviewer name.']
      : note.length < 3 ? ['note', 'Enter at least 3 characters for the decision note. For example, “Reviewed supplier terms.”']
      : !confirmed ? ['confirmed', 'Confirm that this decision applies to a simulation only.'] : null
    if (invalid) {
      setError(invalid[1])
      form.elements.namedItem(invalid[0]).focus()
      return
    }
    setSaving(true)
    setError('')
    try {
      await api(`approvals/${id}`, {
        decision: fields.get('decision'), reviewer, note, confirmed,
      })
      dialog.current.close()
      await refresh()
    } catch (failure) {
      setError(failure.message)
      await refresh().catch(() => {})
    } finally {
      setSaving(false)
    }
  }
  return <>
    <div className="page-heading">
      <div className="context"><span className="context-mark" /> HUMAN OVERSIGHT</div>
      <h1>Governance &amp; audit</h1>
      <p>Review proposed actions and inspect the local decision history.</p>
    </div>
    <section className="card governance-card">
      <div className="chart-title"><div><h2>Approval queue</h2><p>Every decision is recorded in simulation mode.</p></div><Tag tone="attention">{data.approvals.filter(item => item.status === 'Pending').length} pending</Tag></div>
      {!data.approvals.length && <div className="empty">Run an agent scenario to generate a review request.</div>}
      {data.approvals.map(item => <article className="approval-item" key={item.id}>
        <div className="approval-header"><div><strong>{item.proposal.label}</strong><small>Request #{item.id} · Run #{item.run_id} · {item.proposal.policy.review_role}</small></div>
          <Tag tone={item.status === 'Approved' ? 'verified' : 'attention'}>
            {item.status === 'Approved' ? <Check size={13} /> : item.status === 'Rejected' ? <X size={13} /> : <Clock3 size={13} />}
            {item.status}
          </Tag></div>
        <p>{item.proposal.action}</p>
        {item.status === 'Pending'
          ? <button className="outline-button" onClick={() => { setError(''); setReview(item) }}>Review simulation <ArrowRight size={15} /></button>
          : <small>{item.reviewer} · {dateTime(item.reviewed_at)}<br />{item.note}</small>}
      </article>)}
    </section>
    <section className="card governance-card">
      <div className="chart-title"><div><h2>Audit history</h2><p>Agent runs, review requests and decisions</p></div><span className="icon-box"><ListChecks size={17} /></span></div>
      {!data.audit.length && <div className="empty">No audit events have been recorded.</div>}
      {data.audit.map(item => <article className="audit-item" key={item.id}>
        <span className="icon-box"><ListChecks size={14} /></span><div><strong>{item.event}</strong><p>{item.detail}</p><small>{dateTime(item.created_at)}</small></div>
      </article>)}
    </section>
    <dialog ref={dialog} onClose={() => setReview(null)} onCancel={event => { if (saving) event.preventDefault() }}>
      {review && <form noValidate onSubmit={event => resolve(event, review.id)}>
        <div className="chart-title"><h2>Review request #{review.id}</h2><button type="button" className="icon-button" aria-label="Close review" disabled={saving} onClick={() => dialog.current.close()}><X size={19} /></button></div>
        <p>{review.proposal.action}</p>
        <div className="policy-box"><ShieldCheck size={17} /><span>{review.proposal.policy.check}</span></div>
        <p className="muted">Synthetic records in this request</p>
        <EvidenceTable rows={review.proposal.rows.filter(row => review.proposal.candidates.some(id =>
          (row.Invoice === id) || row.Invoices?.split(', ').includes(id)))} />
        <label>Decision<select name="decision"><option>Approved</option><option>Rejected</option></select></label>
        <label>Reviewer name<input name="reviewer" minLength={2} maxLength={80} required /></label>
        <label>Decision note<textarea name="note" minLength={3} maxLength={500} required rows={2}
          aria-describedby="decision-note-hint" /></label>
        <small id="decision-note-hint">At least 3 characters. Briefly explain your decision.</small>
        <label className="check-label"><input type="checkbox" name="confirmed" required /> I confirm this decision applies to a simulation only.</label>
        {error && <div className="error" role="alert">{error}</div>}
        <button className="primary-button" disabled={saving}>{saving ? 'Recording…' : 'Record decision'}</button>
      </form>}
    </dialog>
  </>
}

function ModelStatus({ status, onRefresh }) {
  return <button type="button" className="model-status" onClick={onRefresh}
    title={status ? `Check Ollama at ${status.endpoint}` : 'Check local Ollama connection'}>
    <span className={`status-light ${status?.connected ? 'online' : ''}`} />
    <span>{status?.connected ? status.model : status ? 'Ollama offline' : 'Checking Ollama'}</span>
  </button>
}

function RunDetails({ run, tab, setTab, openGovernance }) {
  if (!run) return <div className="empty">Run a scenario or ask a question to see supporting evidence.</div>
  if (tab === 'Tools') return <div className="run-details">
    <h3>Tool execution log <span>Run #{run.id}</span></h3>
    {run.logs.map((log, index) => <div className="tool-row" key={index}>
      <span className="icon-box"><Activity size={14} /></span>
      <div><strong>{log.name}</strong><small>{log.status}{log.records !== null && ` · ${log.records} sample rows`}</small></div>
      <span className="tool-duration">{number.format(log.duration_ms)} ms</span>
    </div>)}
  </div>
  return <div className="run-details">
    {run.analyses.map(item => <section key={item.tool}>
      <h3>{item.label}</h3>
      <Tag tone="verified"><BadgeCheck size={12} /> Verified ARIS aggregates</Tag>
      <dl className="evidence-metrics">{Object.entries(item.metrics).map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      {item.rows.length > 0 && <><Tag>Synthetic invoice records</Tag><EvidenceTable rows={item.rows} /></>}
      <div className="recommendation">
        <h4>Business impact</h4><p>{item.impact}</p>
        <h4>Recommended action</h4><p>{item.action}</p>
      </div>
      {item.policy && <div className="policy-box"><ShieldCheck size={18} /><div>
        <strong>{item.policy.eligible ? 'Simulation review' : 'No eligible action'}</strong>
        <p>{item.policy.review_role} · Simulation only</p><p>{item.policy.check}</p>
        {item.policy.eligible && <button className="text-button" onClick={openGovernance}>Open approval queue <ArrowRight size={14} /></button>}
      </div></div>}
    </section>)}
    <button className="text-button" onClick={() => setTab('Tools')}>View execution log <ArrowRight size={14} /></button>
  </div>
}

function AgentWorkspace({ status, refreshStatus, runs, active, setActive, busy, send, error, openGovernance, clearChat }) {
  const [tab, setTab] = useState('Chat')
  const [input, setInput] = useState('')
  const scroll = useRef(null)
  useEffect(() => {
    if (tab === 'Chat' && (runs.length || busy || error)) scroll.current.scrollTop = scroll.current.scrollHeight
  }, [runs, busy, tab, error])
  function submit(event) {
    event.preventDefault()
    if (!input.trim() || busy) return
    setInput('')
    setTab('Chat')
    send(input)
  }
  function show(run, view) {
    setActive(run)
    setTab(view)
  }
  return <aside className="agent card" aria-label="Agent workspace">
    <div className="agent-header">
      <span className="agent-mark"><Sparkles size={21} /></span>
      <div className="agent-heading"><h2>Agent workspace</h2><p>Local AP analyst</p></div>
      <ModelStatus status={status} onRefresh={refreshStatus} />
    </div>
    <div className="agent-tabs" aria-label="Workspace view">
      {[['Chat', Sparkles], ['Evidence', FileText], ['Tools', Activity]].map(([name, Icon]) =>
        <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}><Icon size={15} />{name}</button>)}
    </div>
        <div className="scenario-list">
          <div className="scenario-heading"><h4>Quick actions</h4>
            <button className="text-button clear-chat" type="button" disabled={!!busy || !runs.length}
              onClick={() => { clearChat(); setTab('Chat'); setInput('') }}>Clear chat</button>
          </div>
          {scenarios.map(({ icon: Icon, ...scenario }) =>
            <button className="scenario" key={scenario.id} disabled={!!busy}
              onClick={() => { setTab('Chat'); send(scenario.prompt, scenario.id) }}>
              <span className="icon-box"><Icon size={17} /></span>
              <span><strong>{scenario.title}</strong><small>{scenario.detail}</small></span><ArrowRight size={16} />
            </button>)}
        </div>
    <div className="agent-scroll" ref={scroll}>
      {tab === 'Chat' ? <>
        {!runs.length && !busy && !error && <p className="empty">Choose a scenario or ask an accounts payable question.</p>}
        {runs.map(run => <div className="turn" key={run.id}>
          <div className="user-message">{run.prompt}</div>
          <div className="answer"><div className="answer-model"><Sparkles size={14} /> {run.engine}{run.analyses.length > 0 && <span className="run-complete"><Check size={14} /> Analysis complete</span>}</div><p>{run.answer}</p>
            {run.analyses.length > 0 && <div className="answer-actions"><button className="text-button" onClick={() => show(run, 'Evidence')}>View evidence <ArrowRight size={14} /></button>
              <button className="text-button" onClick={() => show(run, 'Tools')}>Tool log</button></div>}
            {run.guidance === 'governance' && <div className="answer-actions">
              <button className="text-button" onClick={openGovernance}>Open Governance <ArrowRight size={14} /></button>
            </div>}
          </div>
        </div>)}
        {busy && <div className="turn"><div className="user-message">{busy}</div>
          <div className="answer loading" role="status"><Sparkles size={17} /> Running analysis…</div></div>}
        {error && <div className="error" role="alert">{error}</div>}
      </> : <RunDetails run={active} tab={tab} setTab={setTab} openGovernance={openGovernance} />}
    </div>
    <div className="agent-bottom">
      <form className="composer" onSubmit={submit}>
        <input aria-label="Ask the agent" value={input} onChange={e => setInput(e.target.value)}
          placeholder="Ask about accounts payable…" maxLength={1000} />
        <button className="send" aria-label="Send message" disabled={!!busy || !input.trim()}><Send size={17} /></button>
      </form>
      <div className="agent-foot"><ShieldCheck size={14} /> Simulation only · Human approval required</div>
    </div>
  </aside>
}

function App() {
  const [page, setPage] = useState('Overview')
  const [data, setData] = useState(null)
  const [status, setStatus] = useState(null)
  const [runs, setRuns] = useState([])
  const [active, setActive] = useState(null)
  const [governance, setGovernance] = useState({ approvals: [], audit: [] })
  const [busy, setBusy] = useState('')
  const [chatError, setChatError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [agentKey, setAgentKey] = useState(0)
  const workspace = useRef(null)

  const refreshGovernance = () => api('governance').then(setGovernance)
  const refreshStatus = () => api('status').then(setStatus).catch(() => setStatus({ connected: false }))
  useEffect(() => {
    api('dashboard').then(setData).catch(failure => setLoadError(failure.message))
    api('runs').then(history => {
      const clearedThrough = Number(localStorage.getItem('rimal-chat-cleared-through') || 0)
      const visible = (history.at(-1)?.id ?? 0) < clearedThrough
        ? history
        : history.filter(run => run.id > clearedThrough)
      if ((history.at(-1)?.id ?? 0) < clearedThrough) localStorage.removeItem('rimal-chat-cleared-through')
      setRuns(visible)
      setActive(visible.findLast(run => run.analyses.length > 0))
    }).catch(failure => setChatError(failure.message))
    refreshGovernance().catch(failure => setLoadError(failure.message))
    refreshStatus()
    const timer = setInterval(refreshStatus, 20000)
    return () => clearInterval(timer)
  }, [])

  async function send(prompt, scenario) {
    if (busy) return
    setBusy(prompt)
    setChatError('')
    try {
      const run = await api('chat', { prompt, scenario, previous_run: active?.id })
      setRuns(current => [...current, run])
      if (run.analyses.length > 0) {
        setActive(run)
        await refreshGovernance()
      }
    } catch (failure) {
      setChatError(failure.message)
    } finally {
      setBusy('')
    }
  }
  function explore(scenario) {
    if (!busy) {
      setAgentKey(key => key + 1)
      send(scenario.prompt, scenario.id)
    }
    workspace.current?.scrollIntoView({ block: 'nearest' })
  }
  function clearChat() {
    localStorage.setItem('rimal-chat-cleared-through', String(runs.at(-1).id))
    setRuns([])
    setActive(null)
    setChatError('')
  }
  function goTo(nextPage) {
    setPage(nextPage)
    window.scrollTo({ top: 0 })
  }
  return <div className="app-shell">
    <header className="sidebar">
      <button className="brand" onClick={() => goTo('Overview')} aria-label="Rimal AP Intelligence Agent home">
        <img className="brand-mark" src={arisLogo} alt="ARIS" width="664" height="277" />
        <span className="brand-name">Rimal</span>
        <span className="brand-subtitle">AP INTELLIGENCE AGENT</span>
      </button>
      <nav aria-label="Main navigation">
        {navigation.map(([name, Icon]) => <button key={name} aria-label={name} title={name} aria-current={page === name ? 'page' : undefined} onClick={() => goTo(name)}>
          <Icon size={17} /><span>{name}</span>
        </button>)}
      </nav>
      <div className="sidebar-meta"><span className="dot pink-dot" /> Local demo</div>
    </header>
    <div className="layout">
      <main>
        {loadError && <div className="error" role="alert">{loadError} <button className="text-button" onClick={() => window.location.reload()}>Reload</button></div>}
        {page === 'Overview' && data && <Hero data={data} onExplore={explore} />}
        {page === 'Invoice explorer' && data && <InvoiceExplorer data={data} />}
        {page === 'Governance' && <Governance data={governance} refresh={refreshGovernance} />}
        {page !== 'Governance' && !data && !loadError && <div className="empty" role="status">Loading case study…</div>}
      </main>
      <div ref={workspace} className="workspace">
        <AgentWorkspace key={agentKey} status={status} refreshStatus={refreshStatus} runs={runs} active={active}
          setActive={setActive} busy={busy} send={send} error={chatError} openGovernance={() => goTo('Governance')} clearChat={clearChat} />
      </div>
    </div>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
