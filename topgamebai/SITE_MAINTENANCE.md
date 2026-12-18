# TopGameBai 维护说明

## 文件与构建

- `article/` 存放原始 DOCX，`assets/` 存放图片、样式和脚本。
- `build_from_docx.py` 生成文章及目录入口，随后调用 Baccarat 生成器和网站整理脚本。
- `build_baccarat.py` 更新 Baccarat 页面、父文章链接及最新文章列表。
- `optimize_site.py` 整理站内链接、图片尺寸、编辑注释和空链接。它不会修改 DOCX。
- 运行 `python3 build_from_docx.py` 前先备份或提交网站文件。脚本会覆盖生成的 HTML。
- 只整理现有 HTML 时运行 `python3 optimize_site.py`。

缺少来源文档时，生成器保留已有页面。Blog 首页目前由已有 HTML 维护，尚无 `blog.docx`。首页来源文件名为 `top-game-bai.docx`。

## 新文章

1. 将 DOCX 放入 `article/`，将对应 WebP 放入 `assets/`。
2. 在生成器中登记文章路径、日期、封面和 Blog 卡片。
3. 按日期从新到旧维护 `blog.html` 的卡片顺序。轮播和文章侧栏从该列表取前 10 篇。
4. 生成后确认目录入口、`_redirects` 和 `sitemap.xml` 已更新。
5. 发布前用静态服务器检查导航、分页、移动端和文章引用。

## 上线检查

静态托管需要支持目录索引。使用 Netlify 时同时发布 `_redirects`。其他托管平台需配置等效规则。确保 HTTPS、压缩和缓存已启用，发布后使用浏览器 Lighthouse 和真实用户数据检查 LCP、INP、CLS。
