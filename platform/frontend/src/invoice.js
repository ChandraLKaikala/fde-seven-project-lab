// Match the API's decimal bounds without rounding through binary floating point.
function cents(raw) {
  if (typeof raw !== 'string' || !/^[0-9]{1,16}(?:\.[0-9]{1,2})?$/.test(raw)) return null;
  const [whole, fraction=''] = raw.split('.');
  return BigInt(whole + fraction.padEnd(2, '0'));
}

export function amountError({net, vat, total}) {
  const [n, v, t] = [net, vat, total].map(cents);
  if ([n, v, t].includes(null)) return 'Invalid decimal amounts';
  return n + v === t ? null : 'Net + VAT does not equal total';
}

export function nextRevision(row, input) {
  const revision = row.revision ?? 0;
  if ((input.revision === undefined ? 0 : input.revision) !== revision)
    throw Error('Review changed. Reload and check the latest fields before continuing.');
  return revision + 1;
}

// Resolve each semantic field once across every recognized spelling.
// Return an empty editable field for conflicting evidence.
export function extract(text) {
  const fields = new Map();
  for (const line of text.split(/\r?\n/)) {
    const i = line.indexOf(':');
    if (i < 0) continue;
    const name = line.slice(0,i).trim().toLowerCase();
    if (!fields.has(name)) fields.set(name,[]);
    fields.get(name).push(line.slice(i+1).trim());
  }
  function value(labels, money=false) {
    const values = labels.flatMap(k=>fields.get(k) || []);
    const unique = new Set(values.map(v=>money && /^\d+,\d{2}$/.test(v) ? v.replace(',','.') : v));
    return unique.size === 1 ? [...unique][0] : '';
  }
  const receipt=/^[^\S\r\n]*(receipt|bon|quittung|reçu)\b/im.test(text);
  const invoice=/^[^\S\r\n]*(invoice|factuur|rechnung|facture)\b/im.test(text);
  return {
    type:receipt===invoice?'unknown':receipt?'receipt':'invoice',
    vendor:value(['vendor','supplier','leverancier','lieferant','fournisseur']),
    document_number:value(['invoice','invoice number','invoice no','invoice #','receipt','receipt number','receipt no','receipt #','factuurnummer','rechnungsnummer','bonnummer','numéro de facture','numéro de reçu']),
    date:value(['date','datum']),currency:value(['currency','valuta','währung','devise']),
    net:value(['net','netto'],true),vat:value(['vat','tax','btw','mwst','tva'],true),
    total:value(['total','totaal','gesamt'],true),
    description:value(['description','omschrijving','beschreibung'])
  };
}

function identity(row) {
  const fields = [row.vendor,row.document_number].map(
    s=>(s || '').trim().replace(/\s+/g,' ').normalize('NFC').toLowerCase()
  );
  return fields.every(Boolean) ? JSON.stringify(fields) : null;
}

function counts(rows) {
  const keys = new Map();
  for (const row of rows) {
    const key = identity(row);
    if (key && row.status !== 'rejected') keys.set(key,(keys.get(key)||0)+1);
  }
  return keys;
}

export function queue(rows) {
  const active = counts(rows);
  return [...rows].reverse().map(row=>['pending','correction_requested'].includes(row.status)
    ? validate(row,active.get(identity(row)) > 1) : row);
}

export function checks(row,rows) {
  const key = identity(row);
  return validate(row,key && rows.some(x=>x.id!==row.id && x.status!=='rejected' && identity(x)===key));
}

function validate(d,duplicate){
 let errors=[];for(const k of ['vendor','document_number','date','currency','net','vat','total'])if(!d[k])errors.push('Missing '+k);
 if(!['invoice','receipt'].includes(d.type))errors.push('Unknown document type');
 if(d.currency!=='EUR')errors.push('Currency must be EUR');
 const validDate=!String(d.date).startsWith("0000-")&&/^\d{4}-\d{2}-\d{2}$/.test(d.date)&&!Number.isNaN(Date.parse(d.date))&&new Date(d.date).toISOString().slice(0,10)===d.date;
 if(!validDate)errors.push('Date must be YYYY-MM-DD');
 const issue=amountError(d);
 if(issue)errors.push(issue);
 const matches=[['cleaning','6100'],['schoonmaak','6100'],['reinigung','6100'],['nettoyage','6100'],['repair','6200'],['reparatie','6200'],['reparatur','6200'],['réparation','6200'],['office','6300'],['kantoor','6300'],['büro','6300'],['bureau','6300'],['travel','6400'],['reis','6400'],['reise','6400'],['voyage','6400']].filter(([w])=>(d.description||'').toLowerCase().includes(w));
 const accounts=new Set(matches.map(([,code])=>code));
 const gl=accounts.size===1 ? [...accounts][0] : null;
 if(!gl)errors.push('No GL suggestion; manual review required');
 if(duplicate)errors.push('Possible duplicate');
 return {...d,errors,gl_account:gl}
}
