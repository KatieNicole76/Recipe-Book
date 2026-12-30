"""Tests for trimming site recipe data, and for the streamed extraction response."""
import json
from unittest import mock

import requests
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from . import services

RECIPE = {'title': 'Eggs', 'recipe_type': 'other', 'ingredients': [], 'steps': 'Boil', 'tags': ['quick']}


class TrimJsonLdTests(SimpleTestCase):
    def test_keeps_recipe_and_drops_the_rest(self):
        trimmed = services.trim_json_ld_recipe({
            'name': 'Eggs', 'recipeIngredient': ['1 egg'], 'review': ['yum'], 'nutrition': {},
            'recipeInstructions': [{
                '@type': 'HowToSection', 'name': 'Cook',
                'itemListElement': [{'@type': 'HowToStep', 'text': 'Boil', 'image': 'x.jpg', 'url': '#1'}],
            }],
        })
        self.assertEqual(trimmed, {
            'name': 'Eggs', 'recipeIngredient': ['1 egg'],
            'recipeInstructions': [{'name': 'Cook', 'itemListElement': [{'text': 'Boil'}]}],
        })

    def test_plain_text_instructions(self):
        data = {'recipeIngredient': ['1 egg'], 'recipeInstructions': 'Boil it'}
        self.assertEqual(services.trim_json_ld_recipe(data), data)

    def test_sends_everything_when_a_main_part_is_missing(self):
        data = {'name': 'Eggs', 'recipeIngredient': ['1 egg'], 'description': 'Boil the egg'}
        self.assertEqual(services.trim_json_ld_recipe(data), data)


class PartialJsonTests(SimpleTestCase):
    def test_reads_unfinished_json(self):
        text = '```json\n{"title": "Eggs", "ingredients": [{"name": "Egg", "amount": 1}, {"name": "Sa'
        self.assertEqual(services._parse_partial_json(text), {
            'title': 'Eggs', 'ingredients': [{'name': 'Egg', 'amount': 1}, {'name': 'Sa'}],
        })

    def test_nothing_yet(self):
        self.assertIsNone(services._parse_partial_json('```json'))

    def test_only_finished_parts_are_shown(self):
        ingredients = [{'name': 'Egg'}, {'name': 'Sa'}]
        self.assertEqual(services._finished_parts({'title': 'Eg'}), {})
        self.assertEqual(services._finished_parts({'title': 'Eggs', 'ingredients': ingredients}), {
            'title': 'Eggs', 'ingredients': [{'name': 'Egg'}],
        })
        self.assertEqual(services._finished_parts({'ingredients': ingredients, 'steps': 'Boil\nAdd sa'}), {
            'ingredients': ingredients, 'steps': 'Boil',
        })

    def test_streams_partials_then_returns_recipe(self):
        text = json.dumps(RECIPE)
        manager = mock.MagicMock()
        manager.__enter__.return_value.text_stream = [text[:40], text[40:]]
        with mock.patch.object(services, 'PARTIAL_INTERVAL_SECONDS', 0), \
                mock.patch.object(services, 'client') as client:
            client.messages.stream.return_value = manager
            events = services._stream_claude_recipe('hi')
            self.assertEqual(next(events)['type'], 'partial')
            self.assertEqual(services.finish(events), RECIPE)


class ExtractionResponseTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.cook = User.objects.create_user('cook')
        self.api.force_authenticate(self.cook)

    def post(self, query, claude, url='/api/recipes/extract-prompt/', data=None):
        with mock.patch.object(services, '_stream_claude_recipe', side_effect=claude):
            response = self.api.post(url + query, data or {'prompt': 'boil an egg'}, format='json')
            if response.streaming:
                return response, [json.loads(line) for line in b''.join(response.streaming_content).splitlines()]
            return response, response.json()

    @staticmethod
    def claude(content):
        yield {'type': 'partial', 'recipe': {'title': 'Eg'}}
        return dict(RECIPE)

    @staticmethod
    def broken(error):
        def claude(content):
            raise error
            yield
        return claude

    def test_plain_json_without_stream(self):
        response, body = self.post('', self.claude)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body['title'], 'Eggs')

    def test_only_the_users_own_tags_are_suggested(self):
        def claude(content):
            self.assertIn('Never make up', content)
            self.assertNotIn('Private', content)
            yield {'type': 'partial', 'recipe': {'tags': ['invented', 'quick']}}
            return {**RECIPE, 'tags': ['invented', 'QUICK ', None]}

        self.cook.tags.create(name='Quick')
        self.cook.tags.create(name='Unrelated')
        User.objects.create_user('other').tags.create(name='Private')
        _, events = self.post('?stream=1', claude)
        self.assertEqual([e['recipe']['tags'] for e in events if 'recipe' in e], [['Quick'], ['Quick']])

    def test_no_tags_are_suggested_when_the_user_has_none(self):
        _, body = self.post('', self.claude)
        self.assertEqual(body['tags'], [])

    def test_streams_events(self):
        _, events = self.post('?stream=1', self.claude)
        self.assertEqual([e['type'] for e in events], ['status', 'partial', 'result'])
        self.assertEqual(events[-1]['recipe']['title'], 'Eggs')

    def test_known_error(self):
        response, body = self.post('', self.broken(ValueError('bad')))
        self.assertEqual((response.status_code, body), (502, {'error': 'Could not turn that into a recipe'}))
        _, events = self.post('?stream=1', self.broken(ValueError('bad')))
        self.assertEqual(events[-1], {'type': 'error', 'error': 'Could not turn that into a recipe'})

    def test_unexpected_error_is_not_leaked(self):
        _, events = self.post('?stream=1', self.broken(RuntimeError('secret')))
        self.assertEqual(events[-1]['type'], 'error')
        self.assertNotIn('secret', events[-1]['error'])

    def test_unreachable_page(self):
        with mock.patch.object(services, 'fetch_json_ld_recipe', side_effect=requests.ConnectionError):
            _, events = self.post('?stream=1', self.claude, '/api/recipes/extract-url/', {'url': 'https://x.test/'})
        self.assertEqual(events[-1], {'type': 'error', 'error': 'Could not fetch that URL'})

    def test_page_photo_is_sent_before_the_recipe(self):
        page = {'image': '/egg.jpg', 'recipeIngredient': ['1 egg'], 'recipeInstructions': 'Boil'}
        with mock.patch.object(services, 'fetch_json_ld_recipe', return_value=page):
            _, events = self.post('?stream=1', self.claude, '/api/recipes/extract-url/', {'url': 'https://x.test/r'})
        partials = [e['recipe'] for e in events if e['type'] == 'partial']
        self.assertEqual(partials[0], {'image_url': 'https://x.test/egg.jpg'})
        self.assertEqual(events[-1]['recipe']['image_url'], 'https://x.test/egg.jpg')
