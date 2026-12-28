"""Shared path tree and zoomable one-level-at-a-time skill map."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen,QBrush,QFont,QFontMetrics,QPalette
from PySide6.QtWidgets import (QApplication,QGraphicsScene,QGraphicsView,QGraphicsPathItem,
                               QTreeWidget,QTreeWidgetItem,QHeaderView,QAbstractItemView,QStyledItemDelegate)
from academy import fa, jalali, STATUS
from design import card,button,row,label,percent
from setup_ui import line
from catalog import kind
from subjects import normalized

ROLE = Qt.UserRole
ACCENT = ROLE + 1


class LessonColors(QStyledItemDelegate):
    """Resolve the current palette without rebuilding a filtered or expanded tree."""
    def initStyleOption(self,option,index):
        super().initStyleOption(option,index)
        if index.data(ACCENT):
            option.palette.setColor(QPalette.Text,option.palette.color(QPalette.Link))


def search_key(text):
    # Persian & Arabic variants, ZWNJ, separators and numerals.
    digits = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')
    return normalized(text.translate(digits)).replace(' ','')


def lesson_tree(l,owner,indices=None,hierarchy=True,selected=None):
    db = owner.db
    current = db.next_index() if selected is None else selected
    h = row(l)
    search = line(h,'جست‌وجو در نام درس و شاخه‌ها…')
    tree = QTreeWidget()
    tree.setItemDelegate(LessonColors(tree))
    tree.setUniformRowHeights(True)
    tree.setRootIsDecorated(hierarchy)
    tree.setHeaderLabels(['درس و شاخه','تاریخ','وضعیت'])
    tree.header().setStretchLastSection(False)
    tree.header().setSectionResizeMode(0,QHeaderView.Stretch)
    tree.header().setSectionResizeMode(1,QHeaderView.Fixed)
    tree.header().resizeSection(1,126)
    tree.header().setSectionResizeMode(2,QHeaderView.Fixed)
    tree.header().resizeSection(2,134)
    tree.setMinimumHeight(345 if hierarchy else 196)
    tree.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    tree.setIndentation(18)
    tree.setAnimated(False)
    nodes,leaves = {},[]
    if hierarchy:
        button(h,'باز کردن همه',tree.expandAll,'flat')
        button(h,'جمع کردن',tree.collapseAll,'flat')
    root = tree.invisibleRootItem()
    chosen = None
    for i in (range(len(db.tasks)) if indices is None else indices):
        t = db.tasks[i]
        parent = root
        branch = db.branches(i)
        if hierarchy:
            for depth,name in enumerate(branch):
                key = tuple(branch[:depth+1])
                if key not in nodes:
                    w = QTreeWidgetItem(parent,[name])
                    w.setToolTip(0,name)
                    nodes[key] = [w,0,0]
                entry = nodes[key]
                entry[1] += t['status']==2
                entry[2] += 1
                parent = entry[0]
        w = QTreeWidgetItem(parent,[fa(i+1)+'   '+t['title'],jalali(db.dates[i]),STATUS[t['status']]])
        w.setToolTip(0,t['title']+'\n'+kind(t['path'])+'   ·   '+' / '.join(branch))
        w.setData(0,ROLE,i)
        leaves.append((w,search_key(' '.join(branch)+' '+t['title']+' '+t['path'])))
        if i==current:
            chosen = w
        if t['status']==2:
            w.setData(2,ACCENT,True)
    for w,n,total in nodes.values():
        w.setText(2,fa(f'{n} از {total}'))
        w.setText(1,percent(n,total))
        w.setData(0,ACCENT,True)
    l.addWidget(tree,1)
    footer = row(l)
    selected_label = label(footer,'','muted',1,True)
    def visit(*args):
        w = tree.currentItem()
        if w and w.data(0,ROLE) is not None:
            owner.go(1,w.data(0,ROLE))
        elif w:
            w.setExpanded(not w.isExpanded())
    tree.setExpandsOnDoubleClick(False)
    tree.itemActivated.connect(visit)
    opener = button(footer,'باز کردن درس',visit,'primary')
    def describe(w,*args):
        selected_label.setText(w.text(0) if w else 'درسی پیدا نشد.')
        opener.setEnabled(w is not None)
        opener.setText('باز کردن درس' if w and w.data(0,ROLE) is not None else 'نمایش شاخه')
    tree.currentItemChanged.connect(describe)
    def filter_items(raw):
        query = search_key(raw)
        tree.setUpdatesEnabled(False)
        tree.setAnimated(False)
        found = None
        for w,txt in leaves:
            w.setHidden(query not in txt)
            if found is None and not w.isHidden():
                found = w
        for w,_,_ in reversed(list(nodes.values())):
            w.setHidden(all(w.child(i).isHidden() for i in range(w.childCount())))
            if query:
                w.setExpanded(not w.isHidden())
        if not query and chosen is not None:
            found = chosen
        tree.setCurrentItem(found)
        if found:
            tree.scrollToItem(found)
        tree.setUpdatesEnabled(True)
        tree.setAnimated(owner.motion_enabled)
        describe(found)
    search.textChanged.connect(filter_items)
    search.returnPressed.connect(visit)
    tree.expandToDepth(0)
    if chosen or leaves:
        w = chosen or leaves[0][0]
        parent = w.parent()
        while parent:
            parent.setExpanded(True)
            parent = parent.parent()
        tree.setCurrentItem(w)
        tree.scrollToItem(w)
    tree.setAnimated(owner.motion_enabled)
    return tree


class Node(QGraphicsPathItem):
    def __init__(self,x,y,title,info,callback,head=False):
        path = QPainterPath()
        path.addRoundedRect(QRectF(x,y,222,70),13,13)
        super().__init__(path)
        self.callback = callback
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(title)
        dark = QApplication.instance().property('academyDark')
        self.setBrush(QColor(('#12665f' if dark else '#096a5e') if head else '#1c3757' if dark else '#ffffff'))
        self.setPen(QPen(QColor('#64cbd1' if dark else '#9ac2ba'),1.4))
        info_color=('#f2fdfa' if dark else '#f3eddf') if head else ('#8bf1dc' if dark else '#08766c')
        for offset,text,size,color in ((9,title,11,'white' if head or dark else '#153942'),
                                      (37,info,9,info_color)):
            font = QFont('Vazirmatn',size)
            from PySide6.QtWidgets import QGraphicsSimpleTextItem
            item = QGraphicsSimpleTextItem(QFontMetrics(font).elidedText(text,Qt.ElideLeft,194),self)
            item.setFont(font)
            item.setBrush(QBrush(QColor(color)))
            item.setPos(x+207-item.boundingRect().width(),y+offset)
            item.setAcceptedMouseButtons(Qt.NoButton)

    def mousePressEvent(self,e):
        e.accept()

    def mouseReleaseEvent(self,e):
        from PySide6.QtCore import QTimer
        if self.contains(e.pos()):
            QTimer.singleShot(0,self.callback)


class Flow(QGraphicsView):
    def __init__(self,owner,l):
        super().__init__()
        self.owner = owner
        self.canvas = QGraphicsScene(self)
        self.setScene(self.canvas)
        self.setMinimumHeight(350)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor('#11243c' if owner.dark else '#f7f9fa'))
        self.setLayoutDirection(Qt.LeftToRight)
        self.setStyleSheet('QGraphicsView{border:0;border-radius:12px;}')
        r = row(l)
        self.back = button(r,'یک سطح بالا',lambda:self.draw(self.path[:-1]))
        self.crumb = label(r,'','tag',1,True)
        button(r,'+',lambda:self.zoom(1.16))
        button(r,'−',lambda:self.zoom(1/1.16))
        button(r,'۱۰۰٪',self.resetTransform)
        l.addWidget(self,1)
        r = row(l)
        self.prev = button(r,'قبلی',lambda:self.draw(self.path,self.offset-8))
        self.hint = label(r,'','muted',1,True)
        self.next = button(r,'بعدی',lambda:self.draw(self.path,self.offset+8))
        self.entries = [(owner.db.branches(i),i) for i in range(len(owner.db.tasks))]
        roots = {p[0] for p,_ in self.entries}
        self.start = [next(iter(roots))] if len(roots)==1 else []
        self.draw(self.start)

    def zoom(self,k):
        if .34<=self.transform().m11()*k<=2.7:
            self.scale(k,k)

    def wheelEvent(self,e):
        if e.modifiers() & Qt.ControlModifier:
            self.zoom(1.15 if e.angleDelta().y()>0 else 1/1.15)
            e.accept()
        else:
            super().wheelEvent(e)

    def draw(self,path,offset=0):
        self.path,self.offset = path,offset
        self.canvas.clear()
        db = self.owner.db
        n = len(path)
        nodes,indices = {},[]
        for parts,i in self.entries:
            if parts[:n]==path:
                indices.append(i)
                key = parts[n] if len(parts)>n else i
                nodes.setdefault(key,[]).append(i)
        subset = list(nodes.items())[offset:offset+8]
        self.prev.setEnabled(offset>0)
        self.next.setEnabled(offset+8<len(nodes))
        self.back.setEnabled(len(path)>len(self.start))
        self.crumb.setText('  /  '.join(([db.cfg['name']] if path[:1]!=[db.cfg['name']] else [])+path))
        self.hint.setText(fa(f'{offset+1} تا {offset+len(subset)} از {len(nodes)}   ·   روی شاخه یا درس بزن. برای جابه‌جایی، زمینه را بکش.'))
        center = (len(subset)-1)*42
        def info(ids):
            return fa(f'{db.done(ids)} از {len(ids)} درس')
        def add(x,y,*args):
            self.canvas.addItem(Node(x,y,*args))
        for j,(key,ids) in enumerate(subset):
            y = j*84
            linepath = QPainterPath()
            linepath.moveTo(345,center+35)
            linepath.cubicTo(273,center+35,293,y+35,222,y+35)
            self.canvas.addPath(linepath,QPen(QColor('#4b9e98'),2))
            if isinstance(key,int):
                t = db.tasks[key]
                add(0,y,t['title'],STATUS[t['status']],lambda i=key:self.owner.go(1,i))
            else:
                add(0,y,key,info(ids),lambda k=key:self.draw(path+[k]))
        add(345,center,path[-1] if path else db.cfg['name'],info(indices),lambda:self.draw(path[:-1] if len(path)>len(self.start) else self.start),True)
        self.canvas.setSceneRect(self.canvas.itemsBoundingRect().adjusted(-14,-16,14,16))
        self.centerOn(275,center+35)
