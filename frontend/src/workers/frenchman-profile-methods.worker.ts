import { analyticSignalProfile } from "../api/magnetic-profile-methods";

type Request = {
  distanceM: number[];
  valuesNt: Array<number | null>;
  continuationHeightM: number;
  peakWindowSamples: number;
};

self.onmessage = (event: MessageEvent<Request>) => {
  try {
    const request = event.data;
    const result = analyticSignalProfile(request.distanceM, request.valuesNt,
      request.continuationHeightM, request.peakWindowSamples);
    self.postMessage({ result });
  } catch (error) {
    self.postMessage({ error: error instanceof Error ? error.message : String(error) });
  }
};
