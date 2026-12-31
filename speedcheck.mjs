/** Browser-side throughput measurement against Cloudflare's documented download endpoint.
 * Only called after an explicit user start. No application analytics or stored IPs.
 */
export const modes = { quick: {size:5_000_000,streams:4}, accurate:{size:25_000_000,streams:4} };
const endpoint = 'https://speed.cloudflare.com/__down';
export function throughputMbps(bytes, milliseconds){
  return bytes>0 && milliseconds>0 ? bytes*8/(milliseconds*1000) : null;
}
export async function measure(mode, signal, onProgress=()=>{}, opts={}){
  const cfg=opts.config||modes[mode], clock=opts.clock||(()=>performance.now()), request=opts.fetcher||fetch;
  if(!cfg)throw new Error('Invalid speed test mode');
  if(signal?.aborted)throw new DOMException('Stopped','AbortError');
  async function run(config, deadline, report) {
    const controller=new AbortController();let bytes=0, timed=false, fail=null, complete=0;
    const stop=()=>controller.abort();signal?.addEventListener('abort',stop,{once:true});
    const timer=setTimeout(()=>{timed=true;controller.abort();},deadline);
    const start=clock();
    const total=config.size*config.streams;
    const stream=async()=>{
      let seen=0;
      try{
        const url=new URL(endpoint);url.searchParams.set('bytes',String(config.size));url.searchParams.set('lc',Date.now().toString(36)+Math.random().toString(36).slice(2));
        const response=await request(url.href,{credentials:'omit',cache:'no-store',mode:'cors',signal:controller.signal});
        if(!response.ok||response.redirected)throw new Error('HTTP '+response.status);
        function add(length){seen+=length;if(seen>config.size)throw new Error('Invalid response length');bytes+=length;report?.({bytes,total,speed:throughputMbps(bytes,clock()-start)});}
        if(response.body?.getReader){
          const reader=response.body.getReader();
          try{while(true){const {done,value}=await reader.read();if(done)break;add(value.byteLength);}}
          finally{reader.releaseLock();}
        }else add((await response.arrayBuffer()).byteLength);
        if(seen!==config.size)throw new Error('Incomplete response');complete++;
      }catch(error){if(!timed&&!signal?.aborted){fail=fail||error;controller.abort();}}
    };
    try{
      await Promise.all(Array.from({length:config.streams},stream));
      if(signal?.aborted)throw new DOMException('Stopped','AbortError');
      if(fail)throw fail;
      if(bytes<1_000_000||(!timed&&complete!==config.streams))throw new Error('Not enough test data');
      const elapsed=clock()-start;return {provider:'Cloudflare Edge',bytes,elapsed_ms:elapsed,download_mbps:throughputMbps(bytes,elapsed),limited:timed,mode};
    }finally{clearTimeout(timer);signal?.removeEventListener('abort',stop);}
  }
  if(!opts.skipWarmup){try{await run({size:1_000_000,streams:1},5000,null);}catch(e){if(signal?.aborted)throw e;}}
  return run(cfg,opts.deadline||15000,onProgress);
}
