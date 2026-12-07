from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import CharacterTextSplitter
from pathlib import Path

loader=PyPDFLoader(Path(__file__).parent / 'dl-curriculum.pdf')

docs=loader.load()

splitter=CharacterTextSplitter(
    chunk_size=100,
    chunk_overlap=0,
    separator=""
)

result=splitter.split_documents(docs)

print(result[1].page_content)


