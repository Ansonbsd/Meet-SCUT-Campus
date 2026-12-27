"""Inspect the loaded rig, the actual dialogue texture, and deformed feet in Chrome."""
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1]
assert url.startswith("http://127.0.0.1:")
errors = []
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome", args=["--mute-audio"])
    p = browser.new_page(viewport={"width": 1280, "height": 800})
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.on("console", lambda msg: errors.append(msg.text[:300]) if msg.type == "error" else None)
    p.route("https://**/*", lambda route: route.abort())
    p.goto(url.rstrip("/") + "/?walk=wushan", wait_until="domcontentloaded")
    try:
        p.wait_for_selector('#roaming[data-phase="ready"]', timeout=18000)
    except Exception:
        print(p.url, errors, p.inner_text('body')[-350:])
        raise
    stats = p.evaluate(r"""async () => {
      const {World} = await import('/walk/world.js')
      const T = await import('/walk/three.js')
      // Inspect the active instance after its next real render. Nothing is
      // exported for debug access in the application.
      const guide = await new Promise(resolve => {
        const update = World.prototype.update
        World.prototype.update = function(...args) {
          World.prototype.update = update
          update.apply(this,args)
          resolve(this.guide)
        }
      })
      const {root,bones} = guide
      // The approach road used to form a wedge above the bottom landing.
      // Sample the rendered surfaces as well as the route graph.
      const ground=root.parent.children.filter(m=>m.isMesh&&!m.isInstancedMesh&&
        /\/(asphalt_01|concrete_pavement|granite_tile_02)\.jpg$/.test(m.material.map?.image?.src))
      const ray=new T.Raycaster()
      for(const x of [778.1,778.3,778.6,779,780,780.5]){
        ray.set(new T.Vector3(x,4,1912),new T.Vector3(0,-1,0))
        const y=ray.intersectObjects(ground,false)[0].point.y
        if(Math.abs(y-(.151+.169*(781-x)/3))>.003)throw Error('Uneven landing at '+x)
      }
      let meshes=0, vertices=0
      root.traverse(m => {
        if (!m.isSkinnedMesh) return
        meshes++
        const {skinIndex,skinWeight,position} = m.geometry.attributes
        vertices+=position.count
        if (position.count!==skinWeight.count || position.count!==skinIndex.count)
          throw Error('Incomplete skin on '+m.name)
        for (let i=0;i<position.count;i++){
          let total=0
          for(let k=0;k<4;k++) {
            const w=skinWeight.getComponent(i,k)
            const idx=skinIndex.getComponent(i,k)
            if(!Number.isFinite(w)||w<0||!m.skeleton.bones[idx])throw Error('Bad joint or weight on '+m.name)
            total+=w
          }
          if(Math.abs(total-1)>.0001)throw Error('Weight sum '+total)
        }
      })
      const face=root.getObjectByName('Xiaohua_Portrait')
      const shoe=root.getObjectByName('Xiaohua_Sole')
      const palms=root.getObjectByName('Xiaohua_Hands')
      if(!palms.geometry.attributes.color || palms.geometry.attributes.position.count<6000)
        throw Error("Missing fused hand surfaces or contact shading")
      const tex=face.material.map
      const jaw=bones.Jaw.quaternion.clone()
      const foot=()=>shoe.getVertexPosition(0,new T.Vector3())
      const rest=foot(), finger=bones.IndexMidL.quaternion.clone()
      const ends=bones.Ends.quaternion.clone()
      window.sampleGuide=()=>({
        version:tex.version, jaw:jaw.angleTo(bones.Jaw.quaternion),
        flex:finger.angleTo(bones.IndexMidL.quaternion), distance:rest.distanceTo(foot()),
        hair:ends.angleTo(bones.Ends.quaternion),
        cheek:tex.image.getContext('2d').getImageData(220,251,1,1).data[0]
      })
      return {meshes, vertices, bones:Object.keys(bones).length,
        face:face.geometry.attributes.position.count, live:tex.isCanvasTexture,
        version:tex.version}
    }""")
    assert stats["bones"] == 54 and stats["meshes"] == 25 and stats["vertices"] > 100000, stats
    assert stats["live"] and stats["face"] >= 468, stats
    p.click('[data-view="portrait"]')
    p.click("#rGo")
    p.wait_for_selector('#roaming[data-phase="speaking"]')
    samples = []
    for _ in range(22):
        p.wait_for_timeout(100)
        samples.append(p.evaluate("sampleGuide()"))
    assert samples[-1]["version"] > stats["version"] + 10, samples
    assert max(s["jaw"] for s in samples) > .006, samples
    assert max(s["flex"] for s in samples) - min(s["flex"] for s in samples) > .01, samples
    assert max(s["hair"] for s in samples) > .001, samples
    assert min(s["cheek"] for s in samples) > 60, samples
    print("Live portrait, jaw and fingers passed", stats, flush=True)
    p.click('[data-view="follow"]')
    p.click("#rNext")
    p.wait_for_selector('#roaming[data-phase="walking"]')
    for _ in range(18):
        p.wait_for_timeout(84)
        if p.evaluate("sampleGuide().distance") > .21:
            break
    else:
        raise AssertionError("Foot surface did not move relative to the body")
    print("Deformed shoe vertices passed")
    # Detached identical rig: sample one settled, flat-ground cycle. Check
    # vertex clearance on both shoes, not just rotations of the thigh bones.
    gait = p.evaluate("""async () => {
      const {student,loadStudent}=await import('/walk/student.js')
      const T=await import('/walk/three.js')
      const rig=student(new T.Scene(),await loadStudent())
      const {root,bones}=rig, shoe=root.getObjectByName('Xiaohua_Sole')
      const v=new T.Vector3(), stride=1.312/48, cycle=[]
      for(let i=0;i<96;i++){
        root.position.z=i*stride
        rig.pose(i/60,1/60,true,false,stride,0,0,0,true)
        root.updateMatrixWorld(true)
        if(i<48)continue
        let left=Infinity,right=Infinity
        for(let j=0;j<shoe.geometry.attributes.position.count;j++){
          shoe.getVertexPosition(j,v)
          if(v.x>0) left=Math.min(left,v.y)
          else right=Math.min(right,v.y)
        }
        cycle.push([left,right,bones.FootR.matrixWorld.elements[14]])
      }
      return cycle
    }""")
    planted = [z for _, _, z in gait[4:20]]
    assert max(planted)-min(planted) < .005, planted
    assert all(-.005 < min(l,r) < .012 for l,r,_ in gait), gait
    assert all(.05 < max(pose[i] for pose in gait) < .11 for i in (0,1)), gait
    assert not errors, errors
    print("Flat-ground stance, stride and toe clearance passed")
    browser.close()
