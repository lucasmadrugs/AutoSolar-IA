import test from "node:test";
import assert from "node:assert/strict";
import { replaceInvoice, acceptCandidate } from "../src/lib/invoiceForm.ts";

const empty = { client_name:"", client_document:"", utility_company:"", uc_number:"", connection_type:"", tariff_brl_kwh:"", consumption_history:[], consumer_class:"", subgroup:"" };
const data = { client_name:"EXEMPLO", client_document:"***", uc_number:"90000000", connection_type:"Bifásico", tariff_brl_kwh:0.92,
  consumer_class:"Residencial", subgroup:"B1", consumption_history:[{month:"MAR/26",kwh:123,origin:"estimado"}] };
const bill = { extracted:{ ...data, fields:Object.fromEntries(Object.keys(data).map(k=>[k,{state:"lido"}])) }, field_provenance:{} };
test("a troca descarta todos os valores anteriores e mantém edições manuais",()=>{
  const first = replaceInvoice(empty, {}, bill, empty);
  assert.equal(first.values.client_name, data.client_name);
  const edited = {...first.values, uc_number:"manual"};
  const next = replaceInvoice(edited,first.derived,{extracted:{client_name:"OUTRO",fields:{client_name:{state:"lido"}}}}, empty);
  assert.deepEqual(next.values,{...empty,client_name:"OUTRO",uc_number:"manual"});
  const fallback = replaceInvoice(edited,first.derived,{extracted:{fields:{}}}, empty);
  assert.deepEqual(fallback.values,{...empty,uc_number:"manual"});
});
test("sem aceite, revisão, ausências e estimativas não preenchem nem entram no cálculo",()=>{
  const preview = { extracted:{...data,fields:{ uc_number:{state:"revisar"},client_document:{state:"revisar"},client_name:{state:"nao_localizado"},tariff_brl_kwh:{state:"estimado"},consumption_history:{state:"revisar"},consumer_class:{state:"lido"},subgroup:{state:"revisar"} }},field_provenance:{client_document:{estado:"bloqueado"}} };
  assert.deepEqual(replaceInvoice(empty,{},preview,empty).values,empty);
  assert.deepEqual(acceptCandidate(preview,"client_document"),{});
  assert.deepEqual(acceptCandidate(preview,"uc_number"),{uc_number:data.uc_number});
  assert.deepEqual(acceptCandidate(preview,"subgroup"),{consumer_class:"Residencial",subgroup:"B1"});
  assert.equal(acceptCandidate(preview,"tariff_brl_kwh").tariff_brl_kwh,"0.92");
  assert.equal(acceptCandidate(preview,"consumption_history").consumption_history[0].origin,"estimado");
});
test("histórico parcial usa meses da competência, sem inserir o consumo proposto",()=>{
  const months=[{month:"MAR/23",kwh:500,origin:"lido"},{month:"FEV/23",kwh:500,origin:"estimado"}];
  const bill={extracted:{consumption_history:months,reference_month:"MAR/23",fields:{reference_month:{state:"lido"},consumption_history:{state:"revisar"}}}};
  const {values}=replaceInvoice(empty,{},bill,empty);
  assert.deepEqual(values.consumption_history.map(m=>[m.month,m.kwh]),[["MAR/23",0],["FEV/23",0]]);
});
