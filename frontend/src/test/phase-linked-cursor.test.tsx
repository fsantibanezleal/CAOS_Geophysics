import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ClassicalPlot } from "../components/PhasePickerPanel";

describe("linked M08 time inspection", () => {
  it.each([false,true])("shows the exact selected sample in the visible interval, Spanish=%s", es => {
    const characteristic=new Float64Array(6000);characteristic[1250]=4.12345;
    const props={result:{characteristic,picks:{P:null,S:null}},start:10,duration:5,cursor:1250,onCursor:()=>{},es};
    const html=renderToStaticMarkup(createElement(ClassicalPlot,props));
    expect(html).toContain(es?"STA/LTA 4,12345":"STA/LTA 4.12345");
    expect(html).toContain('class="cursor-line"');
    const outside=renderToStaticMarkup(createElement(ClassicalPlot,{...props,cursor:1500}));
    expect(outside).not.toContain('class="cursor-line"');
  });
});
