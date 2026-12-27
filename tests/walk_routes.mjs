// Offline topology and route regression. Run with Node 22+ from repository root.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {prepare,tours,route,distance} from '../web/walk/routes.js'

const photos=JSON.parse(fs.readFileSync('web/landmarks.json'))
for(const site of Object.keys(tours)){
 const data=prepare(JSON.parse(fs.readFileSync('web/walk/'+site+'.json')))
 const {nodes,links,buildings,edges,stops,places}=data
 assert.equal(places.length,buildings.length)
 assert.equal(nodes.length,links.length)
 const seen=new Set([0])
 for(const i of seen)for(const j of links[i])seen.add(j)
 assert.equal(seen.size,nodes.length)
 const ids=new Map(nodes.map((p,i)=>[p,i]))
 const stopIds=new Set()
 for(const s of stops){
  assert(!stopIds.has(s.node),s.name)
  stopIds.add(s.node)
  // Limit snapping drift from the intended viewing point, not building centre.
  assert(distance(nodes[s.node],tours[site][s.i][2])<55,s.name)
  if(s.photo)assert.equal(photos[s.photo]?.campus,site)
 }
 let count=0
 for(const a of stops)for(const b of stops){
  if(a===b)continue
  const path=route(data,a.node,b.node)
  assert.equal(path[0],nodes[a.node])
  assert.equal(path.at(-1),nodes[b.node])
  for(let i=1;i<path.length;i++)assert(links[ids.get(path[i-1])].includes(ids.get(path[i])))
  count++
 }
 if(site==='wushan'){
  const stairs=route(data,stops[2].node,stops[3].node)
  assert(stairs.some(([x,z])=>Math.abs(x-720)<6&&Math.abs(z-1912)<1))
 }
 for(const place of places)assert(seen.has(place.node))
 const length=edges.reduce((s,[a,b])=>s+distance(nodes[a],nodes[b]),0)
 console.log(site,stops.length,'stops,',count,'directed routes,',places.length,'buildings,',length.toFixed(1),'m')
}
