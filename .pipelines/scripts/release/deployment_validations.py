import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

EXPECTED_ANSWER = 'RangerAi'
QUERY = 'What service are you dedicated to?, return the service name and nothing else'
INSTRUCTIONS = 'you are a helpful agent that is dedicated to AI Service name RangerAi and nothing else'

EXIT_OK = 0
EXIT_VALIDATION_FAILED = 1
EXIT_BAD_SETTINGS = 2
EXIT_AUTH_FAILED = 3


class ValidationError(Exception):
    def __init__(self, message: str, exit_code: int = EXIT_VALIDATION_FAILED):
        super().__init__(message)
        self.exit_code = exit_code


def load_foundry_settings(settings_path: Path) -> dict:
    """Return the foundryAgents.infrastructure section the validation needs."""
    if not settings_path.is_file():
        raise ValidationError(f'Settings file not found: {settings_path}', EXIT_BAD_SETTINGS)
    try:
        infrastructure = json.loads(settings_path.read_text(encoding='utf-8'))['foundryAgents']['infrastructure']
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValidationError(f'Settings file has no foundryAgents.infrastructure section: {error!r}', EXIT_BAD_SETTINGS)
    missing = [key for key in ('foundryModelDeploymentName', 'foundryProjectEndpoint') if not infrastructure.get(key)]
    if missing:
        raise ValidationError(f'Settings are missing: {", ".join(missing)}', EXIT_BAD_SETTINGS)
    return infrastructure


def answer_matches(answer: object) -> bool:
    """Compare ignoring case and surrounding punctuation, since model output varies slightly."""
    return re.sub(r'[^a-z0-9]', '', str(answer).lower()) == EXPECTED_ANSWER.lower()


def classify_error(error: Exception) -> ValidationError:
    text = str(error)
    if re.search(r'\b(401|403)\b|PermissionDenied|AuthenticationFailed|Unauthorized|Forbidden', text):
        return ValidationError(
            'The pipeline identity is not authorised to call the model. Grant it a data-plane role '
            f'such as "Cognitive Services OpenAI User" on the Foundry account. Detail: {text[:300]}',
            EXIT_AUTH_FAILED,
        )
    if re.search(r'\b404\b|DeploymentNotFound', text):
        return ValidationError(f'Model deployment was not found. Detail: {text[:300]}')
    return ValidationError(f'Model call failed: {text[:300]}')


async def ask_model(infrastructure: dict) -> str:
    from agent_framework import Agent
    from agent_framework.foundry import FoundryChatClient
    from azure.identity import AzureCliCredential

    agent = Agent(
        client=FoundryChatClient(
            project_endpoint=infrastructure['foundryProjectEndpoint'],
            model=infrastructure['foundryModelDeploymentName'],
            credential=AzureCliCredential(),
        ),
        name='deployment-validation-agent',
        instructions=INSTRUCTIONS,
    )
    return str(await agent.run(QUERY))


def validate(settings_path: Path, ask=ask_model) -> str:
    infrastructure = load_foundry_settings(settings_path)
    try:
        answer = asyncio.run(ask(infrastructure))
    except ValidationError:
        raise
    except Exception as error:
        raise classify_error(error)
    if not answer_matches(answer):
        raise ValidationError(f'Unexpected model answer {answer!r}; expected {EXPECTED_ANSWER!r}.')
    return answer


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Validate the Foundry model deployment after a release.')
    parser.add_argument('--settings', required=True, help='Environment settings file.')
    args = parser.parse_args(argv)
    try:
        answer = validate(Path(args.settings))
    except ValidationError as error:
        print(f'##vso[task.logissue type=error]{error}')
        print(f'Failed to validate Foundry deployment: {error}')
        return error.exit_code
    print(f'RAI Foundry deployment validated: {answer}')
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
