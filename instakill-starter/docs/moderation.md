# Moderation

The default is `classifier`: on our 76 lab posts it reached 92.1% accuracy, 1.00 precision, 0.83 recall, and 0.91 F1, versus 88.2%, 0.94, 0.81, and 0.87 for the local LLM. The classifier was also faster (2,003 ms median per post versus 3,397 ms). Its model has 125M parameters; Gemma 4 E2B requires several GB, with exact memory depending on quantization and context length. These are local CPU timings from one run, not general performance guarantees.

The LLM is available through `SPAM_FILTER=llm`, and both filters can be compared with `POST /moderation/check`. Filter errors never reject posts: newly created or updated posts remain `unchecked`.

One known weakness: both models miss some soft spam and engagement bait, such as a seemingly casual request to share a post.
