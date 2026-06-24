import os

from django.db import models
from pgvector.django import VectorField


class Document(models.Model):
    """
    文档/公告元数据
    """

    # 文档处理状态枚举Status
    class Status(models.TextChoices):
        PENDING = 'pending', '待处理'
        PROCESSING = 'processing', '处理中'
        COMPLETED = 'completed', '已完成'
        FAILED = 'failed', '失败'

    # 数据来源枚举Source
    class Source(models.TextChoices):
        UPLOAD = 'upload', '前端上传'
        ANNOUNCEMENT = 'announcement', '公告语料'
        SEED = 'seed', '种子导入'

    title = models.CharField(verbose_name='标题', max_length=500, blank=True)
    file = models.FileField(verbose_name='文件', upload_to='documents/%Y/%m/%d', blank=True, null=True)
    file_type = models.CharField(verbose_name='文件类型', max_length=20, blank=True)
    source = models.CharField(verbose_name='来源', max_length=20, choices=Source.choices, default=Source.UPLOAD)
    status = models.CharField(verbose_name='状态', max_length=20, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(verbose_name='错误信息', blank=True, null=True)

    # 公告语料可选字段（JSON 解析时填入，上传文件可为空）
    stock_code = models.CharField(verbose_name='证券代码', max_length=10, blank=True, null=True)
    stock_name = models.CharField(verbose_name='证券简称', max_length=50, blank=True, null=True)
    announcement_no = models.CharField(verbose_name='公告编号', max_length=30, blank=True, null=True)

    raw_metadata = models.JSONField(verbose_name='原始元数据', default=dict, blank=True)
    chunk_count = models.PositiveIntegerField(verbose_name='切片数量', default=0)

    created_at = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    updated_at = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'documents'
        ordering = ['-created_at']

    def __str__(self):
        # 示例字符串展示，有标题显示标题，无则展示文档主键编号
        return self.title or f'Document#{self.pk}'

    @property
    def filename(self):
        if self.file:
            return os.path.basename(self.file.name)
        return ''


class ParentChunk(models.Model):
    """
    父块：较大的文本块，保持上下文完整性
    """
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='parent_chunks',
        verbose_name='所属文档',
    )
    chunk_index = models.PositiveIntegerField(verbose_name='父块序号')
    content = models.TextField(verbose_name='父块内容')
    section_title = models.CharField(verbose_name='章节标题', max_length=200, blank=True)
    page_number = models.PositiveIntegerField(verbose_name='页码', null=True, blank=True)

    class Meta:
        db_table = 'parent_chunks'
        ordering = ['document_id', 'chunk_index']
        unique_together = [('document', 'chunk_index')]

    def __str__(self):
        return f'ParentChunk#{self.pk} (doc={self.document_id}, idx={self.chunk_index})'


class Chunk(models.Model):
    """
    子块：较小的文本块，用于精确检索
    """
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='chunks',
        verbose_name='所属文档',
    )
    chunk_index = models.PositiveIntegerField(verbose_name='子块序号')
    content = models.TextField(verbose_name='子块内容')
    embedding = VectorField(dimensions=512)

    parent_chunk = models.ForeignKey(
        ParentChunk,
        on_delete=models.CASCADE,
        related_name='child_chunks',
        verbose_name='所属父块',
        null=True,
        blank=True,
    )

    section_title = models.CharField(verbose_name='章节标题', max_length=200, blank=True)
    page_number = models.PositiveIntegerField(verbose_name='页码', null=True, blank=True)

    class Meta:
        db_table = 'chunks'
        ordering = ['document_id', 'chunk_index']
        unique_together = [('document', 'chunk_index')]

    def __str__(self):
        return f'Chunk#{self.pk} (doc={self.document_id}, idx={self.chunk_index})'
