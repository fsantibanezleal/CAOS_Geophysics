import { fitEquivalentSources, type SourceCovariance, type SourceFit, type SourceSettings } from "../api/gravity-equivalent-sources";
import { parseSourceStations } from "../api/gravity-source-input";
import { selectEquivalentSources, type SelectionSettings } from "../api/gravity-source-selection";

let model:SourceFit|null=null;
self.onmessage = (event:MessageEvent<{kind:"fit";text:string;settings:SourceSettings;selection?:SelectionSettings;covariance?:SourceCovariance} | {kind:"point";x:number;y:number;z:number} | {kind:"height";height:number}>) => {
  try {
    const request=event.data;
    if(request.kind==="fit") {
      const stations=parseSourceStations(request.text);
      const selection=request.selection?selectEquivalentSources(stations,request.settings,request.selection,request.covariance):null;
      if(selection&&!selection.fit){self.postMessage({error:"No candidate passed spatial validation.",scores:selection.scores});return;}
      model=selection?.fit??fitEquivalentSources(stations,request.settings,true,request.covariance);
      const {predict: _predict, ...fit}=model;
      self.postMessage({kind:"fit",fit,scores:selection?.scores??[],selected:selection?.selected??null});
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
