import { Cable, Check, CircuitBoard, FolderClosed, SquareActivity, Zap } from "lucide-react";
import { Diagram } from "./Diagram";
import s from "./landing.module.css";

const metrics = [
  { Icon: Zap, label: "Potência", value: "10,54 kWp" },
  { Icon: SquareActivity, label: "Inversor", value: "10,0 kW" },
  { Icon: CircuitBoard, label: "Disjuntor", value: "40 A" },
  { Icon: Cable, label: "Cabo CA", value: "10 mm²" },
];
const steps = ["Fatura", "Cálculo", "Proposta", "ART", "Unifilar .DXF", "Memorial"];

export function ProjectPreview() {
  return (
    <figure className={s.preview}>
      <figcaption>
        <FolderClosed aria-hidden />
        <strong>Projeto <span>AS-2026-0001</span></strong>
        <span className={s.status}>Dimensionado</span>
        <span className={s.caption}>Prévia ilustrativa</span>
      </figcaption>
      <dl className={s.metrics}>
        {metrics.map(({ Icon, label, value }) => (
          <div key={label}>
            <dt><Icon aria-hidden />{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className={s.blueprint}><Diagram id="projeto" /></div>
      <ol aria-label="Etapas concluídas" className={s.pipeline}>
        {steps.map(step => <li key={step}><Check aria-hidden />{step}</li>)}
      </ol>
    </figure>
  );
}
