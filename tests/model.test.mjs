import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {catalogue,measure,filteredRows,exportCSV,monthRange,chartMonths} from '../web/model.mjs';
const index=JSON.parse(readFileSync(new URL('../web/data/index.json',import.meta.url)));
const data=catalogue(JSON.parse(gunzipSync(readFileSync(new URL('../web/data/'+index.captures[0].file,import.meta.url)))));
// Fixed examples exercise the calculation even if CER later revises a historic month.
const sourceSettings=(products,utilizationPoints=[])=>({products,utilizationPoints});
const tm=sourceSettings(['domestic heavy','domestic light','refined petroleum products']);
const key=sourceSettings(['domestic heavy','domestic light'],['Haskett']);
const point=(name,definition,entries)=>({point:name,source:definition,months:new Map([['2026-09',entries.map(
 ([product,throughput,available])=>({product,throughput,available,nameplate:null,trade:'export',direction:'south'})
)]])});
const a=point('A',tm,[['domestic heavy',0,null],['domestic light',8.18,null],['refined petroleum products',6.93,null]]);
const s=point('B',tm,[['domestic heavy',4,null],['domestic light',34.21,null]]);
const system=point('system',tm,[['total',null,145]]);
const ks=point('Haskett',key,[['total',null,97.62],['domestic heavy',96.57,97.62],['domestic light',0,97.62]]);
test('point and product values preserve a zero, absent row and separate system capacity',()=>{
  assert.equal(measure(a,'2026-09','domestic heavy').flow,0);
  assert.equal(measure(s,'2026-09','refined petroleum products').flow,null);
  assert.equal(measure(s,'2026-09').flow,null);
  assert.equal(measure(system,'2026-09').available,145);
  assert.equal(measure(a,'2026-09').available,null);
  assert.equal(measure(system,'2026-09').utilization,null);
});
test('matching Keystone point capacity is counted once and never attributed to one product',()=>{
  const m=measure(ks,'2026-09');
  assert.equal(m.available,97.62);assert.equal(m.flow,96.57);
  assert.equal(m.utilization,100*96.57/97.62);
  assert.equal(measure(ks,'2026-09','domestic heavy').available,null);
  assert.equal(measure(ks,'2006-01').flow,null);
});
test('CSV contains actual unrounded rows including capacity and empty source strings',()=>{
  const rows=filteredRows(data,['trans-mountain:Burnaby','trans-mountain:Westridge'],'domestic light','2026-09','2026-09');
  const expected=data.rows.filter(r=>r.month==='2026-09' && r.source==='trans-mountain' && ['Burnaby','Westridge'].includes(r.point) && r.product==='domestic light');
  assert.deepEqual(rows,expected);assert.ok(rows.length);
  assert.match(exportCSV(rows),/domestic light/);assert.ok(exportCSV(rows).includes(String(rows[0].throughput)));
  assert.ok(exportCSV([{...rows[0],point:'=TEST'}]).includes('"\'=TEST"'));
});
test('calendar range includes missing months and handles a year boundary',()=>{
  assert.deepEqual(monthRange('2025-12','2026-02'),['2025-12','2026-01','2026-02']);
  for(const args of [['2026-13','2026-14'],['2020-03','2020-01']])assert.throws(()=>monthRange(...args));
});
test('new point uses its capture settings; unequal direction and trade rows preclude summation',()=>{
  const base={point:'New',source:{products:['p','q'],utilizationPoints:[]},months:new Map([['2010-01',[
    {product:'p',trade:'export',direction:'east',throughput:2,available:null,nameplate:null},
    {product:'q',trade:'local',direction:'east',throughput:3,available:null,nameplate:null}]]])};
  assert.equal(measure(base,'2010-01').flow,null);
  base.months.get('2010-01')[1].trade='export';
  assert.equal(measure(base,'2010-01').flow,5);
  assert.equal(measure(base,'2010-01').utilization,null);
});

test('chart windows count back from the last month and retain a partial first window',()=>{
  const range=monthRange('2024-01','2025-02');
  assert.deepEqual(chartMonths(range,'2024-01'),['2024-01','2024-02']);
  assert.deepEqual(chartMonths(range,'2024-03'),range.slice(-12));
  assert.deepEqual(chartMonths(range,'2025-02'),range.slice(-12));
  assert.deepEqual(chartMonths(range,'2023-12'),[]);
});
