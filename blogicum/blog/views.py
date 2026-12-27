from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileEditForm
from .models import Category, Comment, Post

User = get_user_model()


def published_posts_queryset(queryset=Post.objects):
    current_time = timezone.now()
    return (
        queryset.select_related('author', 'category', 'location')
        .filter(
            is_published=True,
            hidden_by_admin=False,
            pub_date__lte=current_time,
            category__is_published=True,
        )
        .annotate(
            comment_count=Count(
                'comments',
                filter=Q(comments__is_published=True),
                distinct=True,
            )
        )
        .order_by('-pub_date')
    )


def is_post_publicly_available(post: Post) -> bool:
    current_time = timezone.now()
    category_ok = post.category is not None and post.category.is_published
    return (
        post.is_published
        and not post.hidden_by_admin
        and post.pub_date <= current_time
        and category_ok
    )


def paginate_queryset(request, queryset, per_page=POSTS_BY_PAGE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    page_obj = paginate_queryset(request, published_posts_queryset())
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        id=post_id,
    )
    can_comment = is_post_publicly_available(post)
    if request.user != post.author and not can_comment:
        raise Http404('Публикация не найдена.')

    comments = post.comments.filter(is_published=True).select_related('author')
    show_moderation_status = request.user == post.author
    return render(
        request,
        'blog/detail.html',
        {
            'post': post,
            'comments': comments,
            'form': CommentForm(),
            'can_comment': can_comment,
            'show_moderation_status': show_moderation_status,
        },
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = published_posts_queryset(category.posts)
    page_obj = paginate_queryset(request, posts)
    return render(
        request,
        'blog/category.html',
        {
            'category': category,
            'page_obj': page_obj,
        },
    )


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    is_owner = request.user == profile_user
    if is_owner:
        posts = (
            profile_user.posts.select_related('author', 'category', 'location')
            .annotate(
                comment_count=Count(
                    'comments',
                    filter=Q(comments__is_published=True),
                    distinct=True,
                )
            )
            .order_by('-pub_date')
        )
    else:
        posts = published_posts_queryset(profile_user.posts)

    page_obj = paginate_queryset(request, posts)
    return render(
        request,
        'blog/profile.html',
        {
            'profile': profile_user,
            'page_obj': page_obj,
            'show_moderation_status': is_owner,
        },
    )


@login_required
def edit_profile(request):
    form = ProfileEditForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    form = PostForm(request.POST or None, files=request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.hidden_by_admin = False
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.id)

    form = PostForm(
        request.POST or None,
        files=request.FILES or None,
        instance=post,
    )
    if form.is_valid():
        updated_post = form.save(commit=False)
        # Если автор сам скрывает пост, это не снятие администратором
        if not updated_post.is_published:
            updated_post.hidden_by_admin = False
        updated_post.save()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.id)

    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'post': post})


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('category'),
        id=post_id,
    )
    if not is_post_publicly_available(post):
        raise Http404('Нельзя комментировать неопубликованный пост.')

    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.is_published = True
        comment.save()
    return redirect('blog:post_detail', post_id=post.id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment.objects.select_related('post', 'post__category'),
        id=comment_id,
        post_id=post_id,
    )
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    if not is_post_publicly_available(comment.post):
        raise Http404('Нельзя редактировать комментарий к скрытому посту.')

    form = CommentForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html',
                  {'form': form, 'comment': comment})


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment.objects.select_related('post', 'post__category'),
        id=comment_id,
        post_id=post_id,
    )
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
