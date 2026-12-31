import {validate,compute} from '../../repo/aie/src/core.js'
import {readFileSync} from 'node:fs'

export function plan(scene){
  validate(scene)
  if(scene.model!=='copy') throw Error('目前只支持写时复制实验')
  const {writes,shared}=scene.inputs
  const shot=(title,writes,shared)=>{
    const inputs={writes,shared}
    return {title,inputs,...compute(scene.model,inputs)}
  }
  return [
    shot('写一页，多一页？',writes,shared),
    shot('先看写时复制',0,0),
    shot('第一次写入',1,0),
    shot('写过的页才需要副本',3,0),
    shot('父进程读到的是什么？',3,0),
    shot('换成共享地址空间',0,1),
    shot('同样写入三个页',3,1),
    shot('共享意味着彼此可见',3,1),
    shot('关键在于是否共享写入',3,0)
  ]
}
if(process.argv[2]) console.log(JSON.stringify(plan(JSON.parse(readFileSync(process.argv[2],'utf8')))))
