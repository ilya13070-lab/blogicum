from django.contrib import admin

from .models import Category, Comment, Location, Post


@admin.action(description='Снять выбранные записи с публикации')
def unpublish_selected(modeladmin, request, queryset):
    queryset.update(is_published=False)


@admin.action(description='Опубликовать выбранные записи')
def publish_selected(modeladmin, request, queryset):
    queryset.update(is_published=True)


@admin.action(description='Снять публикации с сайта (администратор)')
def admin_unpublish_posts(modeladmin, request, queryset):
    queryset.update(is_published=False, hidden_by_admin=True)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'is_published', 'created_at')
    list_filter = ('is_published', 'created_at')
    search_fields = ('title', 'slug')
    list_per_page = 10
    actions = (unpublish_selected, publish_selected)


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_published', 'created_at')
    list_filter = ('is_published', 'created_at')
    search_fields = ('name',)
    list_per_page = 10
    actions = (unpublish_selected, publish_selected)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'category',
        'location',
        'pub_date',
        'is_published',
        'hidden_by_admin',
    )
    list_filter = ('is_published', 'hidden_by_admin', 'category', 'pub_date')
    search_fields = ('title', 'text', 'author__username')
    list_per_page = 10
    actions = (admin_unpublish_posts, unpublish_selected, publish_selected)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'post', 'is_published', 'created_at', 'text')
    list_filter = ('is_published', 'created_at', 'author')
    search_fields = ('text', 'author__username', 'post__title')
    list_per_page = 10
    actions = (unpublish_selected, publish_selected)
