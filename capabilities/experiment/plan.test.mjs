import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {plan} from './plan.mjs'

const scene=JSON.parse(readFileSync(new URL('../../repo/aie/examples/narrated.json',import.meta.url)))
test('私有映射和共享地址空间的三页写入结果',()=>{
  const shots=plan(scene)
  assert.equal(shots.length,9)
  assert.deepEqual(shots.map(s=>s.total),[6,6,7,9,9,6,6,6,9])
  assert.deepEqual(shots.map(s=>s.visible),[0,0,0,0,0,0,3,3,0])
})
test('使用输入的分镜和讲解顺序，拒绝缺失、越界和额外字段',()=>{
  const first={title:'共享',text:'两个写入页',inputs:{shared:1,writes:2}}
  const steps=plan({...scene,shots:[first,scene.shots[2]]})
  assert.deepEqual(steps.map(s=>s.visible),[2,0])
  assert.equal(steps[0].text,first.text)
  for(const shots of [[],[{...first,inputs:{writes:7,shared:0}}],[{...first,extra:1}],[{...first,text:'x'.repeat(33)}],Array(21).fill(first)])
    assert.throws(()=>plan({...scene,shots}))
})
