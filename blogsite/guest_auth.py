# Lets an unregistered visitor play a contest without signing up.
#
# get_current_player()/Player below is what the live contest-playing flow
# (quiz/views.py) actually uses: a guest is identified purely by a random
# key kept in their browser session - never a row in the Users table.
# Submission/Leaderboard accept that key in place of a real user (see
# quiz/models.py). Nothing here touches the database to make a guest
# "exist" - the only write is to request.session, same as any other
# session data.
#
# ensure_guest_login()/generate_guest_username() below are kept only for
# quiz/qotd_views.py (Question of the Day), which is currently disabled
# (see blog/urls.py) and whose models (QOTDSubmission) still require a
# real User row - not worth migrating for a feature nothing can reach.

import random
import secrets

from django.contrib.auth import login
from django.contrib.auth.models import User

GUEST_USERNAME_MIN = 100000
GUEST_USERNAME_MAX = 999999

SESSION_GUEST_KEY = 'guest_key'
SESSION_GUEST_LABEL = 'guest_label'


class Player:
	"""Whoever's making this request - either a real logged-in Django User,
	or an anonymous guest identified only by a key in their session. Pass
	this anywhere the app used to pass a plain User for the current player
	(see get_current_player)."""

	def __init__(self, user = None, guest_key = None, guest_label = None):

		self.user = user
		self.guest_key = guest_key
		self.guest_label = guest_label

	@property
	def is_guest(self):

		return self.user is None

	@property
	def display_name(self):

		return self.user.username if self.user else self.guest_label

	@property
	def identity_key(self):
		"""A string that's unique to this player, real or guest - for
		"is this row mine" comparisons (e.g. highlighting your own row on
		a leaderboard)."""

		return 'user:{}'.format(self.user.username) if self.user else 'guest:{}'.format(self.guest_key)

	def submission_filter(self):
		"""Kwargs to filter a Submission/Leaderboard queryset down to just
		this player's rows."""

		if self.user:
			return {'user': self.user}

		return {'user__isnull': True, 'guest_key': self.guest_key}

	def row_kwargs(self):
		"""Kwargs to pass when constructing a new Submission/Leaderboard
		row for this player."""

		if self.user:
			return {'user': self.user, 'guest_key': None, 'guest_label': None}

		return {'user': None, 'guest_key': self.guest_key, 'guest_label': self.guest_label}

	def __eq__(self, other):

		if not isinstance(other, Player):
			return NotImplemented

		return self.identity_key == other.identity_key

	def __hash__(self):

		return hash(self.identity_key)


def get_current_player(request):
	"""Returns a Player for whoever's making this request - the real
	logged-in user if there is one, otherwise a guest identity stored
	entirely in their browser session (never a row in the Users table),
	creating one first if this is their first request this session."""

	if request.user.is_authenticated:
		return Player(user = request.user)

	guest_key = request.session.get(SESSION_GUEST_KEY)
	guest_label = request.session.get(SESSION_GUEST_LABEL)

	if not guest_key:

		# A random label is enough - it's just a display name (two guests
		# sharing one is harmless cosmetically), not an identity. The real
		# identity is guest_key, which at 32 hex chars of randomness isn't
		# going to collide, so unlike the old generate_guest_username()
		# this needs no uniqueness check (and so no database query) at all.
		guest_key = secrets.token_hex(16)
		guest_label = 'guest{}'.format(random.randint(GUEST_USERNAME_MIN, GUEST_USERNAME_MAX))

		request.session[SESSION_GUEST_KEY] = guest_key
		request.session[SESSION_GUEST_LABEL] = guest_label

	return Player(guest_key = guest_key, guest_label = guest_label)


def generate_guest_username():

	while True:

		candidate = 'guest{}'.format(random.randint(GUEST_USERNAME_MIN, GUEST_USERNAME_MAX))

		if not User.objects.filter(username = candidate).exists():
			return candidate


def ensure_guest_login(request):
	"""Returns an authenticated user for this request, creating and
	logging in a guest account first if the visitor isn't signed in.

	Only used by the (currently disabled) Question of the Day feature -
	see get_current_player/Player above for the live contest-playing flow,
	which doesn't create a database row for guests at all."""

	if request.user.is_authenticated:
		return request.user

	guest = User(username = generate_guest_username())
	guest.set_unusable_password()
	guest.save()

	guest.profile.is_guest = True
	guest.profile.save()

	login(request, guest, backend = 'django.contrib.auth.backends.ModelBackend')

	return guest
