"""
Tests for TikTok extraction: the caption is used on its own when it has the
whole recipe, and the video is only transcribed when something is missing.
"""
from unittest import mock

from django.test import SimpleTestCase

from . import services

URL = 'https://www.tiktok.com/@cook/video/1'
INGREDIENTS = [{'name': 'Egg', 'amount': 1, 'unit': 'whole', 'notes': ''}]


def fake_claude(outcomes):
    outcomes = iter(outcomes)

    def stream(content):
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        yield {'type': 'partial', 'recipe': {'title': outcome['title']}}
        return outcome
    return stream


def recipe(ingredients=INGREDIENTS, steps='Boil 1 egg', title='Eggs'):
    return {'title': title, 'recipe_type': 'other', 'steps': steps, 'ingredients': ingredients, 'tags': ['quick']}


class TiktokExtractionTests(SimpleTestCase):
    def extract(self, claude, caption='Boil an egg', transcript='spoken words', user_prompt=None):
        info = {'description': caption, 'thumbnail': 'https://img/t.jpg', 'webpage_url': URL}
        with mock.patch.object(services, 'fetch_tiktok_info', return_value=info), \
                mock.patch.object(services, 'transcribe_tiktok_audio', return_value=transcript) as self.transcribe, \
                mock.patch.object(services, '_stream_claude_recipe', side_effect=fake_claude(claude)) as self.claude:
            self.events = []
            events = services.extract_recipe_from_tiktok(URL, existing_tags=['Quick', 'Spicy'], user_prompt=user_prompt)
            while True:
                try:
                    self.events.append(next(events))
                except StopIteration as done:
                    return done.value

    def test_complete_caption_skips_transcription(self):
        result = self.extract([recipe()])
        self.transcribe.assert_not_called()
        self.assertEqual(self.claude.call_count, 1)
        self.assertEqual(result['steps'], 'Boil 1 egg')
        self.assertEqual(result['image_url'], 'https://img/t.jpg')
        self.assertEqual(result['source_url'], URL)
        self.assertEqual(result['tags'], ['Quick'])

    def test_missing_piece_falls_back_to_transcript_with_caption(self):
        incomplete = {
            'no steps': recipe(steps=''),
            'null steps': recipe(steps=None),
            'no ingredients': recipe(ingredients=[]),
            'null ingredients': recipe(ingredients=None),
            'unnamed ingredient': recipe(ingredients=[{'name': None}]),
        }
        for label, first in incomplete.items():
            with self.subTest(label):
                result = self.extract([first, recipe(title='From video')])
                self.transcribe.assert_called_once_with(URL, mock.ANY)
                second_prompt = self.claude.call_args_list[1].args[0]
                self.assertIn('Boil an egg', second_prompt)
                self.assertIn('spoken words', second_prompt)
                self.assertEqual(result['title'], 'From video')

    def test_unparseable_caption_falls_back_to_transcript(self):
        result = self.extract([ValueError('no json'), recipe(title='From video')])
        self.assertEqual(result['title'], 'From video')

    def test_empty_caption_goes_straight_to_transcript(self):
        self.extract([recipe()], caption='')
        self.transcribe.assert_called_once()
        self.assertEqual(self.claude.call_count, 1)

    def test_complete_user_description_skips_transcription(self):
        self.extract([recipe()], caption='', user_prompt='boil 1 egg')
        self.transcribe.assert_not_called()
        self.assertIn('boil 1 egg', self.claude.call_args.args[0])

    def test_no_transcript_keeps_caption_result(self):
        result = self.extract([recipe(steps='')], transcript='')
        self.assertEqual(self.claude.call_count, 1)
        self.assertEqual(result['ingredients'], INGREDIENTS)

    def test_failed_second_pass_keeps_caption_result(self):
        result = self.extract([recipe(steps=''), ValueError('no json')])
        self.assertEqual(result['ingredients'], INGREDIENTS)

    def test_nothing_found_returns_empty_recipe(self):
        result = self.extract([], caption='', transcript='')
        self.claude.assert_not_called()
        self.assertEqual(result['ingredients'], [])
        self.assertEqual(result['source_url'], URL)

    def test_second_pass_keeps_showing_what_the_caption_had(self):
        self.extract([recipe(steps=''), recipe(title='From video')])
        last = [e for e in self.events if e['type'] == 'partial'][-1]['recipe']
        self.assertEqual(last['title'], 'From video')
        self.assertEqual(last['ingredients'], INGREDIENTS)

    def test_ingredients_swap_only_once_the_new_list_is_finished(self):
        first = recipe(steps='')
        new = [{'name': 'Butter'}]
        writing = services._combine_passes(first, {'ingredients': new})
        finished = services._combine_passes(first, {'ingredients': new, 'steps': ''})
        self.assertEqual(writing['ingredients'], INGREDIENTS)
        self.assertEqual(finished['ingredients'], new)


class SmallestFormatTests(SimpleTestCase):
    def test_picks_smallest_with_picture_and_sound(self):
        info = {'formats': [
            {'format_id': 'audio', 'ext': 'mp4', 'vcodec': 'none', 'acodec': 'aac', 'filesize': 1},
            {'format_id': 'unknown-size', 'ext': 'mp4', 'vcodec': 'h264', 'acodec': 'aac', 'filesize': None},
            {'format_id': 'big', 'ext': 'mp4', 'vcodec': 'h265', 'acodec': 'aac', 'filesize': 90},
            {'format_id': 'small', 'ext': 'mp4', 'vcodec': 'h265', 'acodec': 'aac', 'filesize': 20},
        ]}
        self.assertEqual(services._smallest_format_id(info), 'small')

    def test_none_when_nothing_suitable(self):
        self.assertIsNone(services._smallest_format_id({}))
        self.assertIsNone(services._download_small_tiktok(None))
