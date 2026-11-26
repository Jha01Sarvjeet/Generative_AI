from statistics import mode

from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser

load_dotenv()

model=ChatOpenAI(model="gpt-4o-mini")


parser=JsonOutputParser()

template = PromptTemplate(
    template='Write a detailed report on {topic} \n {format_instruction}',
    input_variables=['topic'],
    partial_variables={'format_instruction':parser.get_format_instructions()}
)

chain=template|model|parser
result = chain.invoke({'topic':'black hole'})

print(result)