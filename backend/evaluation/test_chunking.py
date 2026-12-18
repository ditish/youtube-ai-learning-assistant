from utils import build_segment_aware_chunks
from types import SimpleNamespace

fetched = [
    SimpleNamespace(
        text="Hello everyone, welcome to this Python tutorial.",
        start=0.0,
        duration=4.5
    ),
    SimpleNamespace(
        text="Today we are going to learn about Python variables.",
        start=4.5,
        duration=5.0
    ),
    SimpleNamespace(
        text="A variable is used to store data in a program.",
        start=9.5,
        duration=5.5
    ),
    SimpleNamespace(
        text="Python supports different data types such as integers and strings.",
        start=15.0,
        duration=6.0
    ),
    SimpleNamespace(
        text="Let's understand this with a simple example.",
        start=21.0,
        duration=4.0
    ),
    SimpleNamespace(
        text="We can create a variable using the assignment operator.",
        start=25.0,
        duration=5.0
    ),
]

test_chunks = build_segment_aware_chunks(fetched, chunk_size=150,
    chunk_overlap=80)

print("Total chunks:", len(test_chunks))

for chunk in test_chunks[:3]:
    print("\n--------------------")
    print("Chunk ID:", chunk.metadata["chunk_id"])
    print("Start:", chunk.metadata["timestamp"])
    print("End:", chunk.metadata["end_timestamp"])
    print("Length:", len(chunk.page_content))
    print("Content:", chunk.page_content[:300])