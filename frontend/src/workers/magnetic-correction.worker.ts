import { correctMagneticField } from "../api/magnetic-field-correction";
import { correctWithIgrf14 } from "../api/igrf14-correction";
import { magneticCorrectionDeclaration, type MagneticInputState } from "../api/magnetic-correction-lineage";

self.onmessage=(event:MessageEvent<{csv:string;mode:"supplied"|"igrf";state:MagneticInputState;aligned:boolean}>)=>{
  try {
    magneticCorrectionDeclaration(event.data.state,event.data.aligned);
    const evaluated=event.data.mode==="igrf"?correctWithIgrf14(event.data.csv,true):undefined;
    self.postMessage({rows:evaluated?.rows??correctMagneticField(event.data.csv,true),model:evaluated?.model});
  } catch(error) {
    self.postMessage({error:error instanceof Error?error.message:String(error)});
  }
};
