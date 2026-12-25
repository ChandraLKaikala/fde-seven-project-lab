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
