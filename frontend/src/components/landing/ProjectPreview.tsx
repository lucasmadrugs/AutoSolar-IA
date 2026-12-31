import { Expand, FolderClosed } from "lucide-react";
import { DemoButton, DemoPipeline } from "./ProjectDemo";
import { arrayPower, Diagram } from "./Diagram";
import s from "./landing.module.css";

const metrics = [
  { label: "Potência", value: arrayPower },
  { label: "Inversor", value: "10,0 kW" },
  { label: "Disjuntor", value: "40 A" },
  { label: "Cabo CA", value: "10 mm²" },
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
        {metrics.map(({ label, value }) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className={`${s.blueprint} document-paper`} data-document-paper="true">
        <Diagram id="projeto" />
        <DemoButton className={s.expand} label="Ver diagrama unifilar" step={4}>
          <span><Expand aria-hidden /></span>
        </DemoButton>
      </div>
      <DemoPipeline />
    </figure>
  );
}
