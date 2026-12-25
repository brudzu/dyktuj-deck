import {test} from "node:test";
import assert from "node:assert/strict";
import {pressed, buttonHandler, timeline,duration} from "../src/controls.mjs";

test("decode both button banks and ignore unrelated input",()=>{
  assert.equal(pressed({ulUpperButtons:512},"L4"),true);
  assert.equal(pressed({ulUpperButtons:1024},"R4"),true);
  assert.equal(pressed({ulButtons:32768},"L5"),true);
  assert.equal(pressed({ulButtons:65536},"R5"),true);
  assert.equal(pressed({ulButtons:32768},"L4"),false);
  assert.equal(pressed({ulButtons:-1},"off"),false);
});
test("hold, release, repeat and dismount",()=>{
  const results=[],pending=new Map();
  const clock={setTimeout(fn,delay){assert.equal(delay,500);pending.set(fn,fn);return fn;},
    clearTimeout(id){pending.delete(id)}};
  const h=buttonHandler(a=>results.push(a),clock);
  const event=bits=>h.handle([{unControllerIndex:1,ulUpperButtons:bits}],{recordKey:"L4",shotKey:"R4",hold:true});
  event(512);event(0);assert.equal(pending.size,0);
  event(512);event(512);assert.equal(pending.size,1);
  pending.forEach(fn=>fn());
  event(512+1024);event(512+1024);event(0);
  assert.deepEqual(results,["recordKey","shotKey"]);
  event(512);h.clear();assert.equal(pending.size,0);
});
test("timestamps preserve speech and order screenshots",()=>{
  const shot={id:"a",ms:500}, intro={ms:0,text:"Cześć"}, part={ms:500,text:"Dalej"};
  assert.deepEqual(timeline({segments:[intro,part],shots:[shot]}),[intro,shot,part]);
  assert.equal(duration(62003),"01:02");
});
