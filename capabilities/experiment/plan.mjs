import {validate,compute} from '../../repo/aie/src/core.js'
import {readFileSync} from 'node:fs'

export function plan(scene){
  validate(scene)
  if(scene.model!=='copy') throw Error('目前只支持写时复制实验')
  if(!scene.shots?.length) throw Error('作品缺少分镜')
  return scene.shots.map(({title,text,inputs})=>({
    title,text,inputs,...compute(scene.model,inputs)
  }))
}
if(process.argv[2]) console.log(JSON.stringify(plan(JSON.parse(readFileSync(process.argv[2],'utf8')))))
