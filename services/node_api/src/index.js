// Educational Node gateway. Real deployments must add authentication, persistence and request limiting.
import Fastify from 'fastify';
import cors from '@fastify/cors';
const app=Fastify({logger:true});
await app.register(cors,{origin:['http://localhost:8080','http://127.0.0.1:8080']});
const intelligence=process.env.ORO_DEMO_API||'http://127.0.0.1:8000';
app.get('/health',async()=>({status:'ok',service:'oro-node-gateway',mode:'prototype'}));
app.get('/reports',async(req,reply)=>forward('/api/v1/reports',req,reply));
app.get('/incidents/geojson',async(req,reply)=>forward('/api/v1/incidents/geojson',req,reply));
app.get('/metrics',async(req,reply)=>forward('/api/v1/metrics',req,reply));
app.post('/reports',async(req,reply)=>forward('/api/v1/reports',req,reply,'POST'));
async function forward(path,req,reply,method='GET'){
 try {let response=await fetch(intelligence+path,{method,headers:{'Content-Type':'application/json'},...(method!=='GET'?{body:JSON.stringify(req.body)}:{})});reply.code(response.status);return await response.json();}
 catch(err){reply.code(502);return {error:'backend unavailable',detail:String(err)}}
}
app.listen({port:Number(process.env.PORT||3000),host:'127.0.0.1'});
