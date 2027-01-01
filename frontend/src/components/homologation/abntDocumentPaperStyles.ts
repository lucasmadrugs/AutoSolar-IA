const abntDocumentPaperStyles = {
  desk: "bg-[var(--surface-subtle)] border border-[var(--border)] p-3 sm:p-6 overflow-x-auto",
  sheet:
    "[color-scheme:only_light] bg-[#ffffff]! text-[#111111]! [--ink:#111111] border border-[#bdbdbd]! shadow-[0_2px_10px_#0000001f] [font-family:Arial,Liberation_Sans,Helvetica_Neue,sans-serif] text-[13px] leading-[1.45] tabular-nums w-full max-w-[794px] min-w-0 mx-auto pt-[18px] pr-[14px] pb-[16px] pl-[18px] sm:pt-[48px] sm:pr-[32px] sm:pb-[32px] sm:pl-[48px] box-border [overflow-wrap:anywhere]",
  runningHeader:
    "flex flex-wrap justify-between items-baseline gap-2 border-b border-[#cccccc]! pb-1.5 mb-4 text-[11px] text-[#444444]",
  runningPage: "text-[#111111] tabular-nums whitespace-nowrap",
  docHeader:
    "flex flex-wrap justify-between items-end gap-3 border-b-[1.5px] border-[#111111]! pb-2.5 mb-3.5",
  docHeaderMain: "flex-[1_1_240px] min-w-0",
  kicker:
    "m-0 mb-[3px] text-[10.5px] font-bold uppercase tracking-[0.04em] text-[#444444]",
  title:
    "m-0 text-[15px] sm:text-[18px] font-bold leading-[1.2] uppercase tracking-[0.02em] text-[#111111]",
  subtitle: "m-0 mt-1 text-[12px] text-[#333333]",
  headerAside:
    "text-[11px] leading-[1.4] text-[#333333] text-left min-[481px]:text-right max-w-full",
  sectionHeading:
    "mt-4 mb-2 pb-[3px] text-[12px] font-bold leading-[1.3] uppercase tracking-[0.03em] text-[#111111] border-b border-[#111111]!",
  notice:
    "bg-[#f5f5f5] border border-[#111111]! border-l-[3px] py-2 px-3 mb-3 text-[11.5px] leading-[1.4] text-[#111111] [&_p]:m-0 [&_p]:mb-1 [&_p:last-child]:mb-0",
  watermark:
    "bg-[#f5f5f5] border-[1.5px] border-dashed border-[#111111]! py-[7px] px-2.5 mb-3 text-[11px] font-bold uppercase tracking-[0.03em] text-[#111111] text-center",
  tableRegion:
    "overflow-x-auto max-w-full mt-1.5 mb-3 focus-visible:outline-[3px] focus-visible:outline-solid focus-visible:outline-[#111111] focus-visible:outline-offset-2",
  table:
    "w-full border-collapse border-y-[1.5px] border-y-[#111111]! bg-[#ffffff] text-[#111111] text-[11.5px] [&_caption]:caption-top [&_caption]:text-left [&_caption]:text-[11px] [&_caption]:font-bold [&_caption]:text-[#333333] [&_caption]:mb-1 [&_thead_th]:bg-[#f5f5f5] [&_thead_th]:text-[#111111] [&_thead_th]:font-bold [&_thead_th]:text-[10.5px] [&_thead_th]:uppercase [&_thead_th]:tracking-[0.02em] [&_thead_th]:text-left [&_thead_th]:py-[6px] [&_thead_th]:px-2 [&_thead_th]:border-b [&_thead_th]:border-[#111111]! [&_tbody_th]:w-[42%] [&_tbody_th]:font-normal [&_tbody_th]:text-[#444444] [&_tbody_th]:text-left [&_tbody_th]:py-[5px] [&_tbody_th]:px-2 [&_tbody_th]:border-b [&_tbody_th]:border-[#d4d4d4]! [&_tbody_th]:align-top [&_tbody_td]:text-[#111111] [&_tbody_td]:py-[5px] [&_tbody_td]:px-2 [&_tbody_td]:border-b [&_tbody_td]:border-[#d4d4d4]! [&_tbody_td]:align-top [&_tbody_td]:[overflow-wrap:anywhere] [&_tbody_tr:last-child_th]:border-b-0 [&_tbody_tr:last-child_td]:border-b-0",
  kvValue: "font-bold",
  mono: "[font-family:Liberation_Mono,DejaVu_Sans_Mono,ui-monospace,monospace] tabular-nums",
  numCell: "text-right whitespace-nowrap",
  centerCell: "text-center",
  formula:
    "bg-[#f5f5f5] border-y border-y-[#cccccc]! border-l-[3px] border-l-[#111111]! py-[7px] px-2.5 [font-family:Liberation_Mono,DejaVu_Sans_Mono,ui-monospace,monospace] text-[11px] leading-[1.4] text-[#111111] mt-1.5 mb-2.5 [overflow-wrap:anywhere]",
  normsList:
    "mt-1 mb-2.5 pl-[18px] list-disc text-[11.5px] leading-[1.42] text-[#111111] [&_li]:mb-[3px]",
  stampOk:
    "inline-block border border-[#111111]! bg-[#ffffff] text-[#111111] py-[1px] px-[5px] text-[10px] font-bold uppercase",
  stampAlert:
    "inline-block border-[1.5px] border-[#111111]! bg-[#f5f5f5] text-[#111111] py-[1px] px-[5px] text-[10px] font-bold uppercase",
  legalTitle:
    "text-center text-[16px] font-bold tracking-[0.06em] uppercase mt-2 mb-1 text-[#111111]",
  legalSubtitle:
    "text-center text-[11px] text-[#333333] uppercase border-b border-[#111111]! pb-2 mb-4",
  partyBlock:
    "border-y border-y-[#111111]! py-2 px-1 mb-3 text-[12.5px] leading-[1.5] text-[#111111]",
  legalParagraph:
    "m-0 mb-3 text-[13px] leading-[1.5] text-left indent-0 min-[481px]:text-justify min-[481px]:indent-12 text-[#111111]",
  legalDate: "m-0 mt-5 text-[13px] leading-[1.5] indent-0 text-[#111111]",
  sigGrid: "flex flex-wrap justify-between items-end gap-6 mt-[22px]",
  sigCol: "flex-[1_1_200px] min-w-0 text-center",
  sigSpace:
    "h-11 flex items-end justify-center pb-1 text-[10.5px] text-[#444444]",
  sigLine:
    "border-t border-[#111111]! pt-[5px] text-[11px] leading-[1.35] text-[#111111]",
  runningFooter:
    "flex flex-wrap justify-between items-baseline gap-2 border-t border-[#cccccc]! pt-1.5 mt-5 text-[10.5px] text-[#444444]",
} as const;

export default abntDocumentPaperStyles;
