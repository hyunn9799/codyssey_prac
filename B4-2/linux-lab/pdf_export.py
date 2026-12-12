"""선택 의존성 PyMuPDF가 있으면 한글 폰트를 포함한 PDF 작성."""
import re,textwrap
def export(path,parts,render):
    import pymupdf as pdf
    doc=pdf.open()
    pages=[]
    for md in parts:
        if md.startswith('# [Bug]'):
            a,b=md.split('### 실행 로그',1)
            pages.extend([a,md.splitlines()[0]+'\n\n### 실행 로그'+b])
        else: pages.append(md)
    css="""body{font-family:sans-serif;color:#17324c;font-size:10.5pt;line-height:1.48}
    h1{font-size:17pt;margin:0 0 12pt;border-bottom:2px solid #11847f;padding-bottom:8pt}
    h2{color:#006b68;font-size:12.5pt;margin:11pt 0 4pt} h3{font-size:10pt;margin:8pt 0 3pt}
    p{margin:5pt 0 7pt}table{width:100%;border-spacing:0;font-size:9pt;margin:6pt 0}
    td{padding:4pt;background-color:#eff5f8;border-bottom:1px solid white}
    tr.first td{background-color:#d8e9ef;color:#006b68;font-weight:bold}
    pre{font-size:8pt;line-height:1.32;background-color:#f1f5f8;padding:6pt;margin:4pt 0}"""
    for i,md in enumerate(pages,1):
        page=doc.new_page(width=595,height=842)
        page.insert_text((38,32),'LINUX    /    PROCESS DIAGNOSTICS                                        LAB     •     '+str(i).zfill(2)+'   /   '+str(len(pages)).zfill(2),fontsize=9,color=(.04,.4,.4))
        md='\n'.join(textwrap.fill(x,width=96,replace_whitespace=False,drop_whitespace=False) if len(x)>96 and x.isascii() and not x.startswith('|') else x for x in md.splitlines())
        body=render(md).replace('<table><tr>','<table><tr class="first">')
        page.insert_htmlbox((36,52,559,807),'<div lang="ko">'+body+'</div>',css=css)
    doc.subset_fonts()
    doc.save(str(path),garbage=4,deflate=True)
