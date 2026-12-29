"""Playwright desktop acceptance using a disposable workspace."""
import sys, tempfile, subprocess
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    proc = subprocess.Popen([sys.argv[1], '--workspace', folder, '--no-open'], stdout=subprocess.PIPE, text=True)
    try:
        proc.stdout.readline()
        url = proc.stdout.readline().strip()
        assert url.startswith('http://127.0.0.1:')
        browser = pw.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.on('dialog',lambda d: d.accept())
        page.goto(url,wait_until='networkidle')
        def click(name):
            page.get_by_role("button",name=name,exact=True).first.click()
        def fill(label,value):
            page.get_by_label(label).first.fill(value)
        click('新建数字人')
        fill('名字','验收教师')
        click('创建并进入')
        click('版本')
        fill('版本说明','开始')
        click('保存版本')
        page.get_by_text('已保存版本。').wait_for()
        click('成长')
        expect(page.locator('.growth input[type=file]')).to_be_enabled()
        page.locator('.growth input[type=file]').set_input_files({'name':'lesson.md','mimeType':'text/markdown','buffer':'数据库恢复'.encode()})
        page.get_by_text('已导入 lesson.md',exact=False).wait_for()
        click('长期记忆')
        fill('记忆内容','优先举例')
        click('加入待确认')
        click('确认记住')
        click('学习记录')
        fill('技能名称','总结')
        fill('学习目标','包含数据库')
        click('开始学习')
        click('开始练习')
        click('评测练习成果')
        page.get_by_label('选择练习成果').select_option(index=1)
        fill('必须包含的文字','数据库')
        click('运行评测')
        click('确认掌握')
        page.get_by_text('已掌握 1 / 1',exact=False).wait_for()
        click('版本')
        fill('版本说明','完成')
        click('保存版本')
        click('查看从起点到目标的变化')
        click('恢复到目标版本')
        page.get_by_text('恢复成功',exact=False).wait_for()
        click('成长')
        expect(page.locator('.growth h3').first).to_contain_text('· 0')
        assert not errors,errors
        print('PASS: browser growth, mastery, compare and restore')
    except Exception:
        if 'page' in locals(): print(page.locator('body').inner_text()[-480:], errors)
        raise
    finally:
        if 'browser' in locals(): browser.close()
        proc.terminate()
        proc.wait(timeout=10)
