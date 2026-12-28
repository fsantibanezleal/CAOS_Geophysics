import { compareMagneticGxf, parseMagneticGxf } from "../api/magnetic-gxf";

self.onmessage=(event:MessageEvent<{bytes:ArrayBuffer;x:number[];y:number[];values:number[][];mask:boolean[][]}>)=>{
  try{
    const {bytes,x,y,values,mask}=event.data;
    const grid=parseMagneticGxf(new TextDecoder("ascii",{fatal:true}).decode(bytes));
    self.postMessage({result:compareMagneticGxf(grid,x,y,values,mask)});
  }catch(e){self.postMessage({error:e instanceof Error?e.message:String(e)});}
};
