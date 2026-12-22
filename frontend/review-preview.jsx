import React from 'react';
import {createRoot} from 'react-dom/client';
import {ShieldCheck} from 'lucide-react';
import ReviewCapacity from './src/ReviewCapacity.jsx';

createRoot(document.getElementById('root')).render(<>
  <header><ShieldCheck size={27}/><b>FraudShield<span> AI</span></b><small>ML Research</small></header>
  <ReviewCapacity report={__REPORT__}/>
  <footer>Offline experiment · Generated transactions only. The Random Forest uses six sandbox features and runs independently of the payment simulator. Select Explore limits to try different review budgets on validation data.</footer>
</>);
