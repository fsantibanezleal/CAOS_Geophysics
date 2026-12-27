import { fitEquivalentSources, type SourceSettings } from "../api/gravity-equivalent-sources";
import { parseSourceStations } from "../api/gravity-source-input";

self.onmessage = (event:MessageEvent<{text:string; settings:SourceSettings}>) => {
  try {
    const stations=parseSourceStations(event.data.text);
    const {predict: _predict, ...fit}=fitEquivalentSources(stations,event.data.settings);
    self.postMessage({fit});
  } catch(error) { self.postMessage({error:error instanceof Error?error.message:String(error)}); }
};
