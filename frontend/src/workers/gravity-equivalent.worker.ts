import { fitEquivalentSources, type SourceFit, type SourceSettings } from "../api/gravity-equivalent-sources";
import { parseSourceStations } from "../api/gravity-source-input";

let model:SourceFit|null=null;
self.onmessage = (event:MessageEvent<{kind:"fit";text:string;settings:SourceSettings} | {kind:"point";x:number;y:number;z:number} | {kind:"height";height:number}>) => {
  try {
    const request=event.data;
    if(request.kind==="fit") {
      const stations=parseSourceStations(request.text);
      model=fitEquivalentSources(stations,request.settings);
      const {predict: _predict, ...fit}=model;
      self.postMessage({kind:"fit",fit});
    } else {
      if(!model)throw new Error("Fit a model before evaluating coordinates.");
      if(request.kind==="point") self.postMessage({kind:"point",prediction:model.predict(request.x,request.y,request.z)});
      else {
        if(!Number.isFinite(request.height)||request.height<Math.max(...model.stations.map(s=>s.z)))throw new Error("Height must be at or above all receivers.");
        const grid=model.grid.map(p=>model!.predict(p.x,p.y,request.height));
        model={...model,grid,settings:{...model.settings,height:request.height}};
        self.postMessage({kind:"height",grid,height:request.height});
      }
    }
  } catch(error) { self.postMessage({error:error instanceof Error?error.message:String(error)}); }
};
