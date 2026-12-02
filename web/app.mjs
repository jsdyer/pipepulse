import {catalogue, measure, monthRange, monthLabel, readablePoint, productLabel, filteredRows, exportCSV} from './model.mjs';
const $=id=>document.getElementById(id);
const nf=new Intl.NumberFormat('en-CA',{maximumFractionDigits:2});
const fmt=value=>value===null?'—':nf.format(value);
const units='thousand m³/day';
const requested=new URLSearchParams(location.search);
let config, index, data, entry, selection, serial=0;
const cache=new Map();
function node(tag,text,className) {
  const e=document.createElement(tag); if(text!==undefined)e.textContent=text;
  if(className)e.className=className; return e;
}
function option(value,text) {return new Option(text,value);}
function title(point) {return point.source.name+' · '+readablePoint(point.point);}
async function getJSON(path) {
  const response=await fetch(path,{credentials:'omit'});
  if (!response.ok) throw Error('Retained data request failed ('+response.status+').');
  return response.json();
}
async function getCapture(path) {
  const response=await fetch('./data/'+path,{credentials:'omit'});
  if(!response.ok)throw Error('Retained snapshot download failed ('+response.status+').');
  if(!('DecompressionStream' in window))throw Error('A browser with gzip support is needed for the full explorer. The worked comparison is available below.');
  const blob=await response.blob();
  const magic=new Uint8Array(await blob.slice(0,2).arrayBuffer());
  // Some hosts deliver an already decompressed body for .gz assets.
  const stream=magic[0]===31 && magic[1]===139 ? blob.stream().pipeThrough(new DecompressionStream('gzip')) : blob.stream();
  return catalogue(await new Response(stream).json());
}
function controls(capture,isInitial) {
  const [first,last]=[data.months.at(0),data.months.at(-1)];
  for(const [idx,id] of ['left','right'].entries()) {
    const select=$(id), prior=isInitial?requested.get(id):select.value;
    const items=[...data.points].sort((a,b)=>title(a[1]).localeCompare(title(b[1])));
    select.replaceChildren(...items.map(([key,point])=>option(key,title(point))));
    select.value=[prior,config.defaultPoints[idx],items[idx]?.[0],items[0][0]].find(key=>data.points.has(key));
  }
  const prior=isInitial?requested.get('product'):$('product').value;
  $('product').replaceChildren(option('','All products'),...data.products.map(v=>option(v,productLabel(v))));
  $('product').value=data.products.includes(prior)?prior:'';
  for(const [id,fallback] of [['from',data.months.at(-12)||first],['to',last]]) {
    const input=$(id), old=isInitial?requested.get(id):input.value;
    input.min=first;input.max=last;
    input.value=old>=first&&old<=last&&/^\d{4}-\d{2}$/.test(old)?old:fallback;
  }
  if($('from').value>$('to').value) $('from').value=$('to').value;
  $('edition').textContent='Observed months '+first+' to '+last;
  $('source-files').replaceChildren(...capture.sources.map(s=>{
    const item=node('li'),link=node('a',s.name+' CSV');link.href=s.url;
    item.append(link,' · '+s.firstMonth+' to '+s.lastMonth+' · '+nf.format(s.rowCount)+' rows');return item;
  }));
  $('checked').textContent='Selected snapshot captured '+capture.capturedAt.replace('T',' ').replace('Z',' UTC')+
    '. Latest successful source check '+index.checkedAt.replace('T',' ').replace('Z',' UTC')+'.';
}
function drawCard(point,result,month) {
  const card=node('article',undefined,'card');
  card.append(node('h3',title(point)),node('p',monthLabel(month)),node('strong',fmt(result.flow)+' '+units),
    node('p','Throughput · '+result.note));
  if(result.available!==null)card.append(node('p','Available capacity '+fmt(result.available)+' '+units));
  if(result.nameplate!==null)card.append(node('p','Nameplate capacity '+fmt(result.nameplate)+' '+units));
  if(result.utilization!==null)card.append(node('p','Utilization '+fmt(result.utilization)+'% of available capacity'));
  return card;
}
function drawChart(months,results,points) {
  const chart=$('chart');
  chart.replaceChildren();
  const visible=months.slice(-12);
  $('chart-range').textContent=visible[0]+' to '+visible.at(-1)+' · '+units;
  const maximum=Math.max(0,...visible.flatMap(month=>results.get(month).map(m=>m.flow??0)));
  for(const month of visible) {
    const line=node('div',undefined,'month-bars'),tracks=node('div',undefined,'tracks');
    line.append(node('span',month),tracks);
    for(const [k,result] of results.get(month).entries()) {
      const desc=title(points[k])+': '+(result.flow===null?'unreported':fmt(result.flow)+' '+units);
      const bar=result.flow===null?node('span','—'):node('div',undefined,'bar '+(k?'b':'a'));
      if(result.flow!==null)bar.style.width=(maximum?100*result.flow/maximum:0)+'%';
      bar.setAttribute('aria-label',desc);bar.title=desc;tracks.append(bar);
    }
    chart.append(line);
  }
}
function render() {
  if(!data)return;
  const keys=[$('left').value,$('right').value],product=$('product').value;
  const from=$('from').value,to=$('to').value;
  try {
    if(keys[0]===keys[1])throw Error('Choose two different reporting points.');
    const months=monthRange(from,to);
    if(from<data.months[0]||to>data.months.at(-1))throw Error('Choose months within this snapshot.');
    const points=keys.map(key=>data.points.get(key));
    const results=new Map(months.map(month=>[month,points.map(p=>measure(p,month,product))]));
    $('cards').replaceChildren(...points.map((p,i)=>drawCard(p,results.get(to)[i],to)));
    drawChart(months,results,points);
    const table=document.createDocumentFragment();
    for(const month of [...months].reverse()) {
      for(const [n,r] of results.get(month).entries()) {
        const row=node('tr');
        for(const item of [month,title(points[n]),fmt(r.flow),fmt(r.available),r.utilization===null?'—':fmt(r.utilization)+'%',r.note])row.append(node('td',item));
        table.append(row);
      }
    }
    $('records').replaceChildren(table);
    $('table-intro').textContent='Throughput and capacity in '+units+'. Utilization equals throughput divided by available capacity. — means unavailable for this selection.';
    selection=filteredRows(data,keys,product,from,to);
    $('download').disabled=!selection.length;
    const params=new URLSearchParams({edition:entry.id,left:keys[0],right:keys[1],from,to});
    if(product)params.set('product',product);
    $('share').href='./?'+params+'#compare';
    $('result').hidden=false;
    $('status').textContent=nf.format(months.length)+' months · '+(product?productLabel(product):'All products')+' · '+nf.format(selection.length)+' source rows in this comparison.';
  } catch(error) {
    $('result').hidden=true; selection=null;$('status').textContent=error.message;
  }
}
async function select(capture,isInitial=false) {
  const token=++serial;
  try {
    if(!capture || !/^captures\/[a-f0-9]{24}\.json\.gz$/.test(capture.file))throw Error('Invalid saved snapshot.');
    $('status').textContent='Opening saved source rows…';
    if(!cache.has(capture.id))cache.set(capture.id,await getCapture(capture.file));
    if(token!==serial)return;
    entry=capture;data=cache.get(capture.id);$('capture').value=entry.id;
    controls(capture,isInitial);render();
    if(isInitial&&requested.has('edition')&&requested.get('edition')!==entry.id)$('status').textContent+=' The requested snapshot is no longer retained. Showing the latest available edition.';
  } catch(error) {
    if(token!==serial)return;
    if(entry)$('capture').value=entry.id;
    $('status').textContent=error.message;
  }
}
$('filters').addEventListener('submit',event=>{event.preventDefault();render();});
$('capture').addEventListener('change',()=>select(index.captures.find(c=>c.id===$('capture').value)));
$('download').addEventListener('click',()=>{
  if(!selection)return;
  const url=URL.createObjectURL(new Blob([exportCSV(selection)],{type:'text/csv;charset=utf-8'}));
  const a=node('a');a.href=url;a.download='pipe-pulse-monthly-rows.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
try {
  [config,index]=await Promise.all([getJSON('./config.json'),getJSON('./data/index.json')]);
  $('capture').replaceChildren(...index.captures.map(c=>option(c.id,c.capturedAt.replace('T',' ').replace('Z',' UTC'))));
  await select(index.captures.find(c=>c.id===requested.get('edition'))||index.captures[0],true);
} catch(error) {$('status').textContent='Could not load the published snapshot. '+error.message;}
