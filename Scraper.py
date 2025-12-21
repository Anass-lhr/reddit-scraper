import requests
import time
import json
import csv
from datetime import datetime


def scrape_comments_recursive(comment_data: dict, depth: int = 0) -> list[dict]:
    comments = []

    if comment_data['kind'] == 't1':
        c_data = comment_data['data']

        comment_info = {
            'author': c_data.get('author', '[deleted]'),
            'body': c_data.get('body', ''),
            'score': c_data.get('score', 0),
            'created_utc': datetime.fromtimestamp(c_data.get('created_utc', 0)).strftime('%Y-%m-%d %H:%M:%S'),
            'depth': depth,
            'is_reply': depth > 0
        }
        comments.append(comment_info)

        replies = c_data.get('replies', '')
        if isinstance(replies, dict) and 'data' in replies:
            children = replies['data'].get('children', [])
            for child in children:
                comments.extend(scrape_comments_recursive(child, depth + 1))

    return comments


def scrape_post_with_comments(post_url: str) -> list[dict]:
    json_url = f"{post_url}.json?limit=100&depth=10"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    try:
        response = requests.get(json_url, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        if len(data) < 2:
            return []

        comments_data = data[1]['data']['children']
        all_comments = []

        for comment in comments_data:
            all_comments.extend(scrape_comments_recursive(comment, depth=0))

        return all_comments

    except Exception as e:
        print(f"  ✗ Error scraping comments: {e}")
        return []


def scrape_reddit_complete(limit_per_subreddit: int = 10) -> list[dict]:
    subreddits = ["ufc", "MMA", "TheDepthsBelow"]
    all_posts_data = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    print("=" * 70)
    print("STARTING REDDIT SCRAPER")
    print("=" * 70)

    for subreddit in subreddits:
        url = f"https://www.reddit.com/r/{subreddit}/.json?limit={limit_per_subreddit}"
        print(f"\n📱 Scraping r/{subreddit}...")

        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            posts = data['data']['children']

            for idx, post in enumerate(posts, 1):
                post_data = post['data']

                print(f"  Post {idx}/{len(posts)}: '{post_data.get('title', '')[:50]}...'")

                post_info = {
                    'subreddit': post_data.get('subreddit', ''),
                    'post_id': post_data.get('id', ''),
                    'title': post_data.get('title', ''),
                    'author': post_data.get('author', '[deleted]'),
                    'description': post_data.get('selftext', ''),  # Post text/description
                    'upvotes': post_data.get('ups', 0),
                    'downvotes': post_data.get('downs', 0),
                    'score': post_data.get('score', 0),
                    'upvote_ratio': post_data.get('upvote_ratio', 0),
                    'num_comments': post_data.get('num_comments', 0),
                    'post_url': f"https://www.reddit.com{post_data.get('permalink', '')}",
                    'external_url': post_data.get('url', ''),
                    'created_utc': datetime.fromtimestamp(post_data.get('created_utc', 0)).strftime(
                        '%Y-%m-%d %H:%M:%S'),
                    'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                }

                media_info = extract_media(post_data)
                post_info.update(media_info)

                print(f"    → Scraping comments...")
                comments = scrape_post_with_comments(post_info['post_url'])
                post_info['comments'] = comments
                post_info['total_comments_scraped'] = len(comments)

                top_level = sum(1 for c in comments if c['depth'] == 0)
                replies = len(comments) - top_level
                print(f"    ✓ Scraped {top_level} comments + {replies} replies")

                all_posts_data.append(post_info)

                time.sleep(1.5)

            print(f"  ✓ Completed r/{subreddit}: {len(posts)} posts")
            time.sleep(2)

        except requests.exceptions.RequestException as e:
            print(f"  ✗ Network ERROR: {e}")
        except Exception as e:
            print(f"  ✗ ERROR: {e}")

    return all_posts_data


def extract_media(post_data: dict) -> dict:
    media_info = {
        'media_type': 'none',
        'image_url': '',
        'video_url': '',
        'thumbnail_url': ''
    }

    if post_data.get('is_video', False):
        media_info['media_type'] = 'video'
        if 'media' in post_data and post_data['media']:
            reddit_video = post_data['media'].get('reddit_video', {})
            media_info['video_url'] = reddit_video.get('fallback_url', '')

    elif 'preview' in post_data and 'images' in post_data['preview']:
        media_info['media_type'] = 'image'
        images = post_data['preview']['images']
        if images:
            source = images[0].get('source', {})
            media_info['image_url'] = source.get('url', '').replace('&amp;', '&')

    elif post_data.get('post_hint') == 'image':
        media_info['media_type'] = 'image'
        media_info['image_url'] = post_data.get('url', '')

    thumbnail = post_data.get('thumbnail', '')
    if thumbnail and thumbnail not in ['self', 'default', 'nsfw', 'spoiler', '']:
        media_info['thumbnail_url'] = thumbnail

    return media_info


def save_to_json(data: list[dict], filename: str = "reddit_data.json") -> None:
    try:
        with open(filename, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
        print(f"\n✓ JSON saved: {filename}")
        print(f"  Total posts: {len(data)}")
    except Exception as e:
        print(f"\n✗ JSON save ERROR: {e}")


def save_to_csv(data: list[dict], filename: str = "reddit_data.csv") -> None:
    try:
        with open(filename, "w", newline="", encoding="utf-8") as file:
            fieldnames = [
                'subreddit', 'post_id', 'post_title', 'post_author', 'post_description',
                'post_score', 'post_upvotes', 'post_downvotes', 'upvote_ratio',
                'post_url', 'external_url', 'media_type', 'image_url', 'video_url',
                'thumbnail_url', 'post_created_utc', 'num_comments',
                'comment_author', 'comment_body', 'comment_score',
                'comment_created_utc', 'comment_depth', 'is_reply'
            ]

            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()

            rows_written = 0

            for post in data:
                if post.get('comments'):
                    for comment in post['comments']:
                        row = {
                            'subreddit': post['subreddit'],
                            'post_id': post['post_id'],
                            'post_title': post['title'],
                            'post_author': post['author'],
                            'post_description': post['description'][:500],  # Limit length
                            'post_score': post['score'],
                            'post_upvotes': post['upvotes'],
                            'post_downvotes': post['downvotes'],
                            'upvote_ratio': post['upvote_ratio'],
                            'post_url': post['post_url'],
                            'external_url': post['external_url'],
                            'media_type': post['media_type'],
                            'image_url': post['image_url'],
                            'video_url': post['video_url'],
                            'thumbnail_url': post['thumbnail_url'],
                            'post_created_utc': post['created_utc'],
                            'num_comments': post['num_comments'],
                            'comment_author': comment['author'],
                            'comment_body': comment['body'][:1000],  # Limit length
                            'comment_score': comment['score'],
                            'comment_created_utc': comment['created_utc'],
                            'comment_depth': comment['depth'],
                            'is_reply': comment['is_reply']
                        }
                        writer.writerow(row)
                        rows_written += 1
                else:
                    row = {
                        'subreddit': post['subreddit'],
                        'post_id': post['post_id'],
                        'post_title': post['title'],
                        'post_author': post['author'],
                        'post_description': post['description'][:500],
                        'post_score': post['score'],
                        'post_upvotes': post['upvotes'],
                        'post_downvotes': post['downvotes'],
                        'upvote_ratio': post['upvote_ratio'],
                        'post_url': post['post_url'],
                        'external_url': post['external_url'],
                        'media_type': post['media_type'],
                        'image_url': post['image_url'],
                        'video_url': post['video_url'],
                        'thumbnail_url': post['thumbnail_url'],
                        'post_created_utc': post['created_utc'],
                        'num_comments': post['num_comments'],
                    }
                    writer.writerow(row)
                    rows_written += 1

        print(f"✓ CSV saved: {filename}")
        print(f"  Total rows: {rows_written}")

    except Exception as e:
        print(f"\n✗ CSV save ERROR: {e}")


def print_statistics(data: list[dict]) -> None:
    print("\n" + "=" * 70)
    print("SCRAPING STATISTICS")
    print("=" * 70)

    total_posts = len(data)
    total_upvotes = sum(post['upvotes'] for post in data)
    total_comments = sum(post['total_comments_scraped'] for post in data)
    total_score = sum(post['score'] for post in data)

    print(f"📊 Total Posts: {total_posts}")
    print(f"👍 Total Upvotes: {total_upvotes:,}")
    print(f"💬 Total Comments+Replies: {total_comments:,}")
    print(f"⭐ Total Score: {total_score:,}")

    if total_posts > 0:
        print(f"📈 Average Score/Post: {total_score / total_posts:.1f}")
        print(f"💭 Average Comments/Post: {total_comments / total_posts:.1f}")

    print("\n📱 By Subreddit:")
    subreddit_stats = {}
    for post in data:
        sub = post['subreddit']
        if sub not in subreddit_stats:
            subreddit_stats[sub] = {'posts': 0, 'comments': 0}
        subreddit_stats[sub]['posts'] += 1
        subreddit_stats[sub]['comments'] += post['total_comments_scraped']

    for sub, stats in subreddit_stats.items():
        print(f"  r/{sub}: {stats['posts']} posts, {stats['comments']} comments")

    print("\n🎬 Media Types:")
    media_counts = {'image': 0, 'video': 0, 'none': 0}
    for post in data:
        media_type = post.get('media_type', 'none')
        media_counts[media_type] = media_counts.get(media_type, 0) + 1

    print(f"  Images: {media_counts['image']}")
    print(f"  Videos: {media_counts['video']}")
    print(f"  Text-only: {media_counts['none']}")

    print("=" * 70)


def main() -> None:
    print("\n🚀 Reddit Complete Scraper")
    print("Scraping posts with: creator, description, images/videos, scores, comments & replies\n")

    data = scrape_reddit_complete(limit_per_subreddit=10)

    if data:
        print_statistics(data)

        print("\n💾 Saving files...")
        save_to_json(data, "reddit_data.json")
        save_to_csv(data, "reddit_data.csv")

        print("\n✅ COMPLETE! Check your files:")
        print("  📄 reddit_data.json - Complete nested data")
        print("  📊 reddit_data.csv - Flat format for Excel/analysis")
    else:
        print("\n❌ No data was scraped")


if __name__ == "__main__":
    main()