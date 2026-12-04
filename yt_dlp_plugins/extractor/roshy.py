import re

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import (
    ExtractorError,
    PACKED_CODES_RE,
    decode_packed_codes,
    extract_attributes,
    js_to_json,
    url_or_none,
    urljoin,
)


class RoshyIE(InfoExtractor):
    IE_NAME = 'roshy'
    _VALID_URL = r'https?://(?:www\.)?roshy\.tv/video/(?P<id>[\w%-]+)/?(?:[?#]|$)'
    _VIDEO_CODE = re.compile(r'^\[?(?P<code>[A-Z]{2,10}-[0-9]{2,6})(?=$|[\]\s-])', re.ASCII | re.IGNORECASE)

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        player = self._search_json(
            r'\.beeteam368_pro_player\(', webpage, 'player configuration', video_id)
        iframe = self._search_regex(
            r'(?i)(<iframe\b[^>]*>)', player.get('video_url') or '', 'player iframe', default='')
        embed_url = url_or_none(urljoin(url, extract_attributes(iframe).get('src')))
        if not embed_url:
            raise ExtractorError('This video has no supported embedded player', expected=True)

        embed_page, embed_response = self._download_webpage_handle(
            embed_url, video_id, 'Downloading embedded player', headers={'Referer': url})
        embed_url = embed_response.url
        stream_headers = {'Referer': embed_url}

        for packed_script in re.finditer(PACKED_CODES_RE, embed_page):
            links = self._search_json(
                r'\blinks\s*=', decode_packed_codes(packed_script.group()),
                'stream URLs', video_id, transform_source=js_to_json, default={})
            # Try the HLS sources in the order used by the embedded player.
            for source in ('hls4', 'hls3', 'hls2'):
                stream_url = url_or_none(urljoin(embed_url, links.get(source)))
                if not stream_url:
                    continue
                formats, subtitles = self._extract_m3u8_formats_and_subtitles(
                    stream_url, video_id, 'mp4', m3u8_id='hls', fatal=False, headers=stream_headers)
                if formats:
                    title = self._og_search_title(webpage, default=video_id)
                    video_code = self._VIDEO_CODE.match(title.strip()) or self._VIDEO_CODE.match(video_id)
                    return {
                        'id': video_id,
                        'title': video_code['code'].upper() if video_code else title,
                        'thumbnail': url_or_none(player.get('video_poster')) or self._og_search_thumbnail(webpage),
                        'formats': formats,
                        'subtitles': subtitles,
                        'http_headers': stream_headers,
                        'age_limit': 18,
                    }

        raise ExtractorError('No playable HLS source was found in the embedded player', expected=True)
