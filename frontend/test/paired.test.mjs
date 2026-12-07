import test from "node:test";
import assert from "node:assert/strict";
import {paired} from "../lib/paired.mjs";
test("two endpoints, reversed fees and coverage gap",()=>{
 const known=paired(20,4,4,10,50,1,2,2), robust=paired(20,0,4,10,50,2,1,known.cost);
 assert.ok(Math.abs(known.cost-41/24)<1e-12);
 assert.ok(Math.abs(robust.cost-41/22)<1e-12);
 assert.ok(Math.abs(robust.max-11/24)<1e-12);
 assert.equal(paired(20,0,4,10,70,1,2,10).cost,null);
 assert.equal(paired(20,0,20,10,50,1,2,10).max,0);
 assert.equal(paired(20,0,20,10,0,1,2,0).cost,0);
 assert.equal(paired(0,0,0,0,100,2,1,1).cost,1);
 assert.throws(()=>paired(20,5,4,10,70,1,2,10));
});
