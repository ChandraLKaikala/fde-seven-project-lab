import { Eval } from "braintrust";
import { dataset, task, scorers } from "./changelog.mjs";
// Explicit opt-in only; configure BRAINTRUST_API_KEY before use.
if (!process.env.BRAINTRUST_API_KEY) throw Error("Configure a Braintrust API key to run hosted evaluation");
const makeScore=(name)=>({input,expected,output})=>({name,score:scorers({input,expected,output})[name]});
await Eval("FDE changelog lab",{data:()=>dataset,task,scores:["accuracy","completeness","formatting"].map(makeScore)});
