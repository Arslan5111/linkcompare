import assert from 'node:assert/strict';
import {measure,throughputMbps} from './speedcheck.mjs';
assert.equal(throughputMbps(5e6,1000),40);
let t=0;
const result=await measure('quick',null,()=>{},{config:{size:1e6,streams:4},fetcher:async()=>new Response(new Uint8Array(1e6)),clock:()=>t+=100,skipWarmup:true});
assert.equal(result.bytes,4e6);assert.ok(result.download_mbps>0);
await assert.rejects(measure('quick',null,()=>{},{config:{size:1e6,streams:2},fetcher:async()=>new Response('wrong'),skipWarmup:true}));
const c=new AbortController();c.abort();await assert.rejects(measure('quick',c.signal));
console.log('Speed engine checks passed');
