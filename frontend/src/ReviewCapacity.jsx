import React, { useState } from 'react';
import { ArrowDownToLine, SlidersHorizontal, LockKeyhole } from 'lucide-react';
import './review.css';

const number = v => v.toLocaleString('en-US');
const rate = (a,b) => b ? (100*a/b).toFixed(1)+'%' : '—';

function download(rows, API) {
  const {cohort,budget} = rows[0];
  const link = document.createElement('a');
  link.download = 'fraudshield_synthetic_'+cohort+'_top'+budget+'.csv';
  if (API) {
    link.href = API+'/api/ml/review-capacity.csv?cohort='+cohort+'&budget='+budget;
  } else {
    const keys = Object.keys(rows[0]);
    const csv = [keys.join(','), ...rows.map(r=>keys.map(k=>r[k]).join(','))].join('\r\n');
    link.href = URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  }
  document.body.appendChild(link);
  link.click();
  link.remove();
  if (!API) setTimeout(()=>URL.revokeObjectURL(link.href),2000);
}

export default function ReviewCapacity({ report, API }) {
  const [mode,setMode] = useState('test');
  const [limit,setLimit] = useState(report.fixed_budget);
  const locked = mode === 'test';
  const budget = locked ? report.fixed_budget : limit;
  const budgets = [...new Set(report.days.filter(r=>r.cohort==='validation').map(r=>r.budget))].sort((a,b)=>a-b);
  const rows = report.days.filter(r=>r.cohort===mode && r.budget===budget);
  if (!rows.length) return <p role="alert">No review data for this selection. Rebuild the sandbox report.</p>;
  const total = key=>rows.reduce((acc,row)=>acc+row[key],0);
  const model=total('model_found'), base=total('amount_found'), foundDelta=model-base;
  const reviews=total('reviews'), cases=total('fraud_cases');
  const peak=Math.max(1,...rows.flatMap(r=>[r.model_found,r.amount_found]));
  const metrics = [
    ['Cases found',model,base],['Precision',rate(model,reviews),rate(base,reviews)],
    ['Recall',rate(model,cases),rate(base,cases)],['False alerts',reviews-model,reviews-base],
    ['Cases missed',cases-model,cases-base]
  ];
  return <section className="rc" aria-label="Fraud review capacity">
    <div className="rc-head">
      <div><div className="rc-kicker">SYNTHETIC BENCHMARK</div>
      <h2>Review capacity</h2></div>
      <button className="rc-download" onClick={()=>download(rows,API)}><ArrowDownToLine size={16}/> Export CSV</button>
    </div>
    <div className="rc-controls">
      <div className="rc-switch" role="group" aria-label="Evaluation data">
        <button aria-pressed={locked} onClick={()=>setMode('test')}><LockKeyhole size={13}/> Test results</button>
        <button aria-pressed={!locked} onClick={()=>setMode('validation')}><SlidersHorizontal size={14}/> Explore limits</button>
      </div>
      <div className="rc-options"><span>Reviews per day</span>
        {locked ? <strong>{budget} · fixed</strong> : budgets.map(n=>
          <button key={n} aria-pressed={n===budget} onClick={()=>setLimit(n)}>{n}</button>)}
      </div>
    </div>
    <div className="rc-story" aria-live="polite">
      <strong>{foundDelta===0 ? 'Both methods found the same number of cases' :
       'The model found '+Math.abs(foundDelta)+(foundDelta>0?' more':' fewer')+' cases'}</strong>
      <p>Each method reviewed {number(reviews)} of {number(total('transactions'))} payments over {rows.length} simulated days.
       {' '}The Random Forest found {model} of {cases} labelled fraud cases. Checking the largest payments first found {base}.</p>
    </div>
    <div className="rc-layout">
      <div className="rc-plot"><h4>Cases found per day</h4>
        <div className="rc-bars">
          {rows.map(r=><div className="rc-pair" key={r.day_no}>
            {['model_found','amount_found'].map(key=><div key={key} className={'rc-bar '+key}
              style={{height:(100*r[key]/peak)+'%'}}><span>{r[key]}</span></div>)}
            <small>D{r.day_no}</small>
          </div>)}
        </div>
        <div className="rc-legend"><span>Random Forest</span><span>Largest first</span></div>
      </div>
      <div className="rc-table"><div className="rc-row rc-label"><span>Metric</span><span>Model</span><span>Largest first</span></div>
        {metrics.map(([label,a,b])=><div key={label} className="rc-row"><span>{label}</span><b>{a}</b><span>{b}</span></div>)}
      </div>
    </div>
    <details><summary>How this comparison works</summary>
      <p>Both approaches rank the same daily queue. SQL takes the first {budget} payments from each ranking. The lists overlap on {total('overlap')} reviews. Fraud labels are used only to count outcomes after ranking.</p>
      <p>Precision is the share of reviews that found fraud. Recall is the share of all labelled fraud cases found. False alerts are legitimate payments selected for review.</p>
      <p>Days 1–7 allow budget comparisons. Days 8–14 use a fixed limit of 100. These are independent draws from the training simulator, so the comparison cannot measure real UPI performance or changes over time. It has no effect on payment decisions.</p>
    </details>
  </section>;
}
