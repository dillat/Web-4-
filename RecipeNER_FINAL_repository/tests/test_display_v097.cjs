// Dependency-free checks of actual frontend helpers and table rendering.
// A minimal DOM double is used: this is not a browser E2E test.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const code=fs.readFileSync(path.join(__dirname,'../frontend/app.js'),'utf8');
class Element{
 constructor(tag){this.tagName=tag;this.children=[];this.textContent='';this.attributes={};}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.children=nodes;}
 querySelector(tag){if(this.tagName===tag)return this;for(const child of this.children){const found=child.querySelector?.(tag);if(found)return found;}return null;}
 setAttribute(k,v){this.attributes[k]=v;}
 focus(){}
 get innerText(){return this.textContent+this.children.map(x=>x.innerText??String(x)).join('');}
}
const ctx=vm.createContext({document:{createElement:t=>new Element(t)},assert,console,selectedChoices:new WeakMap()});
const extract=(start,end)=>code.slice(code.indexOf(start),code.indexOf(end));
vm.runInContext(extract('function el(','function notice(')+extract('function table(','function highlight(')+extract('function decimalText(','function resultCard(')+extract('function scaledNormalized(',"$('scale').onclick="),ctx);
const exact=(value,approximate=false)=>({kind:'exact',value,approximate});
const row=(name,display_name,amount,unit,normalized_amount)=>({name,display_name,amount,unit,normalized_amount});
let rows=[row('белокочанной капусты','белокочанная капуста','около одного','кг',exact(1,true)),row('мясного фарша','мясной фарш','500','г',exact(500)),row('круглого риса','круглый рис','100','г',exact(100)),row('сметаны','сметана','100','г',exact(100)),row('растительного масла','растительное масло','две','ст. л.',exact(2)),{...row('воды','вода','300','мл',exact(300)),alternative_items:[row('воды','вода','300','мл',exact(300)),row('бульона','бульон','300','мл',exact(300))]},row('соли','соль','0','г',exact(0)),row('перца','перец','0,0000001','г',exact(1e-7)),row('муки','мука','25–30','г',{kind:'range',min:25,max:30}),row('зелени','зелень','немного',null,{kind:'qualitative'}),{...row('лимона','лимон','половина','шт.',exact(.5)),alternative_items:[row('лимона','лимон','половина','шт.',exact(.5)),row('уксуса','уксус','немного',null,{kind:'qualitative'})]}];
ctx.rows=rows;
vm.runInContext(`const tableResult=ingredientTable(rows), tr=tableResult.querySelector('tbody').children;
const cells=i=>tr[i].children.map(x=>x.innerText);
assert.deepEqual(Array.from(tableResult.querySelector('thead').children[0].children.map(x=>x.innerText)),['Название','Количество (текст)','Единица','Числовое значение']);
assert.deepEqual(Array.from(cells(10)).slice(1),['половина','шт.','0,5']);
assert.equal(textAmountLabel({amount:null}),'Не определено');
assert.equal(formatNormalized({kind:'unknown'}),'Не распознано');
assert.equal(formatNormalized({kind:'range',min:2,max:3,approximate:true}),'≈2–3');
assert.equal(textAmountLabel({amount:'1/2'}),'1/2');
assert.equal(textAmountLabel({amount:'0'}),'0');
assert.deepEqual(Array.from(cells(0)),['белокочанная капуста','около одного','кг','≈1']);
assert.deepEqual(Array.from(cells(1)),['мясной фарш','500','г','500']);
assert.deepEqual(Array.from(cells(2)),['круглый рис','100','г','100']);
assert.deepEqual(Array.from(cells(3)),['сметана','100','г','100']);
assert.deepEqual(Array.from(cells(4)),['растительное масло','две','ст. л.','2']);
assert.deepEqual(Array.from(cells(5)).slice(1),['300','мл','300']);
tr[5].querySelector('button').onclick();
assert.ok(cells(5)[0].endsWith('бульон'));
assert.deepEqual(Array.from(cells(5)).slice(1),['300','мл','300']);
assert.deepEqual(Array.from(cells(6)).slice(1),['0','г','0']);
assert.deepEqual(Array.from(cells(7)).slice(1),['0,0000001','г','0,0000001']);
assert.deepEqual(Array.from(cells(8)).slice(1),['25–30','г','25–30']);
assert.deepEqual(Array.from(cells(9)).slice(1),['немного','—','—']);
tr[10].querySelector('button').onclick();assert.ok(cells(10)[0].endsWith('уксус'));
assert.deepEqual(Array.from(cells(10)).slice(1),['немного','—','—']);
assert.equal(choiceState(rows[0]).rawAmount,'около одного');assert.equal(choiceState(rows[0]).amount,'≈1');
assert.equal(choiceState(rows[4]).amount,'2');assert.equal(choiceState(activeChoice(rows[5])).name,'бульон');
assert.equal(scaledNormalized(rows[0].normalized_amount,2,'≈1'),'≈2');
assert.equal(scaledNormalized(rows[6].normalized_amount,2,'0'),'0');
assert.equal(scaledNormalized(rows[7].normalized_amount,2,'0,0000001'),'0,0000002');
assert.equal(scaledNormalized(rows[8].normalized_amount,2,'25–30'),'50–60');
assert.equal(scaledNormalized(rows[9].normalized_amount,2,'немного'),'немного');`,ctx);
if(process.argv[2]){
 const replay=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 for(const result of Object.values(replay.recipes['recipener (10).json'].results)){
  ctx.current=result.recipe_items;
  vm.runInContext(`{const trs=ingredientTable(current).querySelector('tbody').children;assert.equal(trs.length,11);for(let i=0;i<9;i++)assert.ok(!['—','Не распознано','null',''].includes(trs[i].children[3].innerText));assert.equal(trs[0].children[1].innerText,'около одного');assert.equal(trs[0].children[3].innerText,'≈1');}`,ctx);
 }
 let count=0;
 for(const recipe of Object.values(replay.recipes))for(const result of Object.values(recipe.results)){
  ctx.current=result.recipe_items;
  vm.runInContext(`{const trs=ingredientTable(current).querySelector('tbody').children;assert.equal(trs.length,current.length);current.forEach((item,i)=>{const options=choicesFor(item);const tr=trs[i];for(let k=0;k<options.length;k++){const a=options[k];assert.equal(tr.children[1].innerText,textAmountLabel(a));assert.equal(tr.children[2].innerText,unitLabel(a,true)??'—');assert.equal(tr.children[3].innerText,formatNormalized(a.normalized_amount));assert.equal(choiceState(a).amount,amountLabel(a));if(options.length>1)tr.querySelector('button').onclick();}});}`,ctx);
  count++;
 }
 console.log(count+' saved-prediction API results: display table and alternative checks PASS');
}
console.log('Frontend helper, table, alternative, scaling and zero-value checks: PASS (DOM double)');
