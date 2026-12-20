import { Cable, CircuitBoard, Expand, FolderClosed, SquareActivity, Zap } from "lucide-react";
import { DemoButton, DemoPipeline } from "./ProjectDemo";
import { Diagram } from "./Diagram";
import s from "./landing.module.css";

const metrics = [
  { Icon: Zap, label: "Potência", value: "10,54 kWp" },
  { Icon: SquareActivity, label: "Inversor", value: "10,0 kW" },
  { Icon: CircuitBoard, label: "Disjuntor", value: "40 A" },
  { Icon: Cable, label: "Cabo CA", value: "10 mm²" },
];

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
      <div className={s.blueprint}>
        <Diagram id="projeto" />
        <DemoButton className={s.expand} label="Ver diagrama unifilar" step={4}>
          <span><Expand aria-hidden /></span>
        </DemoButton>
      </div>
      <DemoPipeline />
    </figure>
  );
}
