import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {plan} from './plan.mjs'

const scene=JSON.parse(readFileSync(new URL('../../repo/aie/examples/pages.json',import.meta.url)))
test('私有映射和共享地址空间的三页写入结果',()=>{
  const shots=plan(scene)
  assert.equal(shots.length,9)
  assert.deepEqual(shots.map(s=>s.total),[6,6,7,9,9,6,6,6,9])
  assert.deepEqual(shots.map(s=>s.visible),[0,0,0,0,0,0,3,3,0])
})
test('保留用户的初始参数，拒绝非法输入',()=>{
  assert.equal(plan({...scene,inputs:{shared:1,writes:4}})[0].visible,4)
  assert.throws(()=>plan({...scene,inputs:{shared:1,writes:9}}))
})
