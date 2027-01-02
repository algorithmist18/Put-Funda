# Importing libraries

from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django import forms 

# Create your models here.

# Picked from a dropdown when scheduling/editing a contest (quiz_schedule.html,
# quiz_edit_contest.html) instead of free-typed. Contests from before this
# existed may still hold other genre text - that's fine, Django's `choices`
# is a form/admin hint, not a database constraint, so old values keep working.
CONTEST_GENRE_CHOICES = [
	('General', 'General'),
	('Entertainment', 'Entertainment'),
	('Sports', 'Sports'),
	('Literature', 'Literature'),
	('India', 'India'),
	('Pop Culture', 'Pop Culture'),
	('Sports & Entertainment', 'Sports & Entertainment'),
	('Arts', 'Arts'),
	('Music', 'Music'),
	('Movies', 'Movies'),
	('Other', 'Other'),
]

class Contest(models.Model):

	host = models.ForeignKey(User, on_delete = models.CASCADE)
	time = models.DateTimeField()
	genre = models.CharField(max_length = 30, default = 'General', choices = CONTEST_GENRE_CHOICES)
	name = models.CharField(max_length = 100, blank = True, default = '')
	description = models.CharField(max_length = 300, blank = True, default = '')
	has_rating_updated = models.BooleanField(default = False, blank = True, null = True)
	time_per_question = models.IntegerField(default = 30, blank = True, null = True)
	valid_for = models.IntegerField(default = 20, blank = True, null = True)

class QuizQuestion(models.Model): 

	question = models.TextField()
	image = models.ImageField(upload_to = 'images/', max_length = 200, blank = True, null = True)
	image_url = models.URLField(blank = True) 
	guess = models.TextField(blank = True)
	answer = models.TextField()
	second_answer = models.TextField(blank = True) 
	third_answer = models.TextField(blank = True)  
	contest = models.ForeignKey(Contest, on_delete = models.CASCADE) 

# Guests (see blogsite/guest_auth.py's Player/get_current_player) never
# get a row in the Users table - they're identified purely by a random
# key kept in their browser session. user is nullable to allow that;
# guest_key/guest_label are only ever set together, in place of user,
# never alongside it. Rating/ELO tracking (RatingHistory, Profile.rating)
# stays real-users-only, so it doesn't need the same treatment - see
# users_in_contest(), which already filters guests out for that.

class Submission(models.Model):

	user = models.ForeignKey(User, on_delete = models.CASCADE, null = True, blank = True)
	guest_key = models.CharField(max_length = 40, null = True, blank = True, db_index = True)
	guest_label = models.CharField(max_length = 20, null = True, blank = True)
	time_taken = models.FloatField()
	answer = models.TextField()
	question = models.ForeignKey(QuizQuestion, on_delete = models.CASCADE)

class RatingHistory(models.Model):

	user = models.ForeignKey(User, on_delete = models.CASCADE)
	contest = models.ForeignKey(Contest, on_delete = models.CASCADE)
	rating_before_contest = models.FloatField(default=1500, blank=True, null=True)
	rating = models.FloatField(default=1500, blank=True, null=True)

class Leaderboard(models.Model):

	rank = models.IntegerField(default=0, blank=True, null=True)
	user = models.ForeignKey(User, on_delete = models.CASCADE, null = True, blank = True)
	guest_key = models.CharField(max_length = 40, null = True, blank = True, db_index = True)
	guest_label = models.CharField(max_length = 20, null = True, blank = True)
	contest = models.ForeignKey(Contest, on_delete = models.CASCADE)
	correct_answers = models.IntegerField(default=0, blank=True, null=True)
	time_taken = models.FloatField(default=0.00, blank=True, null=True)

	# True if this player finished after the contest's valid_for window
	# had already closed - shown with an asterisk on the leaderboard
	played_late = models.BooleanField(default = False, blank = True, null = True)

class QuestionOfTheDay(models.Model):

	question = models.TextField()
	image = models.ImageField(upload_to = 'images/', max_length = 200, blank = True, null = True)
	image_url = models.URLField(blank = True)
	answer = models.TextField()
	second_answer = models.TextField(blank = True)
	third_answer = models.TextField(blank = True)
	date = models.DateField(unique = True)
	created_by = models.ForeignKey(User, on_delete = models.CASCADE)
	created_at = models.DateTimeField(auto_now_add = True)

class QOTDSubmission(models.Model):

	user = models.ForeignKey(User, on_delete = models.CASCADE)
	qotd = models.ForeignKey(QuestionOfTheDay, on_delete = models.CASCADE)
	answer = models.TextField()
	is_correct = models.BooleanField(default = False)
	time = models.DateTimeField(auto_now_add = True)

	class Meta:

		unique_together = ('user', 'qotd')

# A question anyone can propose for a future Question of the Day. Stays
# 'pending' until the QOTD releaser approves it (turning it into a real
# QuestionOfTheDay, queued after whatever's already scheduled) or rejects it.
QOTD_SUGGESTION_STATUS_CHOICES = [
	('pending', 'Pending'),
	('approved', 'Approved'),
	('rejected', 'Rejected'),
]

class QOTDSuggestion(models.Model):

	question = models.TextField()
	image = models.ImageField(upload_to = 'images/', max_length = 200, blank = True, null = True)
	image_url = models.URLField(blank = True)
	answer = models.TextField()
	second_answer = models.TextField(blank = True)
	third_answer = models.TextField(blank = True)
	submitted_by = models.ForeignKey(User, on_delete = models.CASCADE, related_name = 'qotd_suggestions')
	status = models.CharField(max_length = 10, choices = QOTD_SUGGESTION_STATUS_CHOICES, default = 'pending')
	created_at = models.DateTimeField(auto_now_add = True)
	reviewed_at = models.DateTimeField(blank = True, null = True)
	released_as = models.ForeignKey(QuestionOfTheDay, on_delete = models.SET_NULL, blank = True, null = True)