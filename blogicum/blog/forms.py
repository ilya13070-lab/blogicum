from datetime import timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Comment, Post

User = get_user_model()


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email')


class PostForm(forms.ModelForm):
    pub_date = forms.DateTimeField(
        label='Дата и время публикации',
        required=False,
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
    )

    class Meta:
        model = Post
        exclude = ('author', 'hidden_by_admin')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.pub_date:
            local_dt = timezone.localtime(self.instance.pub_date)
            self.initial['pub_date'] = local_dt.strftime('%Y-%m-%dT%H:%M')

    def clean_pub_date(self):
        pub_date = self.cleaned_data.get('pub_date')
        now_dt = timezone.now()
        if not pub_date:
            return now_dt

        # При редактировании разрешаем оставить старую дату, если пользователь её не менял
        if self.instance and self.instance.pk and self.instance.pub_date:
            if pub_date == self.instance.pub_date:
                return pub_date

        if pub_date < now_dt - timedelta(minutes=1):
            raise ValidationError(
                'Нельзя указывать дату публикации в прошлом. '
                'Выберите текущее время или отложенную публикацию.'
            )
        return pub_date


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)