export const fields = ['month','source','point','direction','trade','product','throughput','available','nameplate'];
const label = value => value.charAt(0).toUpperCase() + value.slice(1);
export const productLabel = label;
export const pointKey = row => row.source + ':' + row.point;
export const monthLabel = month => new Intl.DateTimeFormat('en-CA',{timeZone:'UTC',month:'long',year:'numeric'}).format(new Date(month+'-01T00:00:00Z'));
export const readablePoint = point => point === 'International boundary at or near Haskett, Manitoba' ? 'Haskett, Manitoba' : label(point);

export function catalogue(data) {
  if (data.schema !== 1 || JSON.stringify(data.fields)!==JSON.stringify(fields) || !Array.isArray(data.rows)) throw Error('Unrecognized snapshot format.');
  const rows=data.rows.map(values=>Object.fromEntries(fields.map((k,i)=>[k,values[i]])));
  const sources=new Map(data.sources.map(s=>[s.id,s]));
  const points=new Map();
  for (const row of rows) {
    const key=pointKey(row);
    if (!points.has(key)) points.set(key,{source:sources.get(row.source),point:row.point,months:new Map()});
    const months=points.get(key).months;
    if (!months.has(row.month)) months.set(row.month,[]);
    months.get(row.month).push(row);
  }
  const months=[...new Set(rows.map(r=>r.month))].sort();
  const products=[...new Set(rows.map(r=>r.product).filter(p=>p && p!=='total'))].sort();
  return {rows,points,months,products};
}

export function monthRange(from,to) {
  const valid = m=>/^\d{4}-(0[1-9]|1[0-2])$/.test(m);
  if (!valid(from)||!valid(to)||from>to) throw Error('Choose a valid start and end month in chronological order.');
  const serial = m=>Number(m.slice(0,4))*12+Number(m.slice(5))-1;
  const count=serial(to)-serial(from)+1;
  if (count>2400) throw Error('Choose a range of 200 years or less.');
  return Array.from({length:count},(_,i)=>{
    const n=serial(from)+i;return String(Math.floor(n/12)).padStart(4,'0')+'-'+String(n%12+1).padStart(2,'0');
  });
}

function uniqueValue(rows, field) {
  const reported = new Set(rows.map(row=>row[field]).filter(value=>value !== null));
  return reported.size===1 ? [...reported][0] : null;
}

export function measure(point,month,product='') {
  const members=point.months.get(month) || [];
  const empty={flow:null,available:null,nameplate:null,utilization:null,note:'No source rows for this month.'};
  if (!members.length) return empty;
  if (product) {
    const selected=members.filter(row=>row.product===product);
    if (!selected.length) return {...empty,note:'No row for this product.'};
    if (selected.length!==1) return {...empty,note:'Multiple trade or direction rows. See the source CSV.'};
    return {...empty,flow:selected[0].throughput,note:'Product throughput. Capacity is published at a broader scope.'};
  }
  const totals=members.filter(row=>row.product===''||row.product==='total');
  const available=uniqueValue(totals,'available'),nameplate=uniqueValue(totals,'nameplate');
  const products=members.filter(row=>row.product && row.product!=='total');
  let flow=uniqueValue(totals,'throughput'),note='Reported total throughput.';
  if (flow===null) {
    const expected=point.source.products;
    const complete=expected.length>0 && products.length===expected.length &&
      expected.every(p=>products.some(r=>r.product===p && r.throughput!==null)) &&
      new Set(products.map(r=>JSON.stringify([r.trade,r.direction]))).size===1;
    if (complete) {
      flow=products.reduce((sum,row)=>sum+row.throughput,0);
      note='Sum of all configured product categories at this point.';
    } else {
      note=products.length?'Incomplete or overlapping product coverage. No total calculated.':'Capacity row only.';
    }
  }
  const utilization=flow!==null && available>0 && point.source.utilizationPoints.includes(point.point)
    ? 100*flow/available : null;
  return {flow,available,nameplate,utilization,note};
}

export function filteredRows(data, keys, product, from, to) {
  return data.rows.filter(r=>keys.includes(pointKey(r)) && r.month>=from && r.month<=to && (!product || product===r.product));
}
export function exportCSV(rows) {
  const header=['Month','Source','Key point','Direction','Trade type','Product','Throughput (1000 m3/d)','Available capacity (1000 m3/d)','Nameplate capacity (1000 m3/d)'];
  const cell=value=>{
    let str=String(value??'');
    if (typeof value==='string' && /^[=+\-@\t\r]/.test(str)) str="'"+str;
    return '"'+str.replaceAll('"','""')+'"';
  };
  return [header,...rows.map(row=>fields.map(f=>row[f]))].map(line=>line.map(cell).join(',')).join('\r\n');
}

// Anchor blocks to the end of the interval to preserve the original latest-year view.
export function chartMonths(months, selected) {
  const i = months.indexOf(selected);
  if (i < 0) return [];
  const end = months.length - 12 * Math.floor((months.length - 1 - i) / 12);
  return months.slice(Math.max(end - 12, 0), end);
}
