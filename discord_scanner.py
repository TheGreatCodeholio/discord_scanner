import argparse
import json
import os
import sys
import time

from dotenv import load_dotenv

from lib.config_handler import load_config_file

from lib.config_module import get_talkgroup_config
from lib.discord_module import post_call_to_discord
from lib.file_module import load_audio_file, load_call_json
from lib.logging_module import CustomLogger
from lib.transcribe_module import transcribe_audio_bytes

app_name = "discord_scanner"
__version__ = "1.0.0"
DEFAULT_TIMEZONE = "America/New_York"

load_dotenv()

root_path = os.getcwd()
config_file_name = "config.json"
config_path = os.path.join(root_path, 'etc')

# Start logger in debug mode
logger_instance = CustomLogger(os.getenv("LOG_LEVEL", 1), f'{app_name}', None, enable_file_logs=False)

main_logger = logger_instance.logger

try:
    config_data = load_config_file(os.path.join(config_path, config_file_name))
    main_logger.set_log_level(config_data["log_level"])

    main_logger.info("Loaded Config File")
except Exception as e:
    print(f'Error while <<loading>> configuration : {e}')
    time.sleep(5)
    exit(1)

def parse_arguments():
    parser = argparse.ArgumentParser(description='Process Arguments.')
    parser.add_argument("-s", "--system_short_name", type=str, help="System Short Name.")
    parser.add_argument("-a", "--audio_wav_path", type=str, help="Path to WAV.")
    args = parser.parse_args()

    return args

def main():
    args = parse_arguments()

    # load audio file bytes
    try:
        audio_bytes = load_audio_file(args.audio_wav_path)
        main_logger.debug("Loaded audio bytes successfully (%d bytes).", len(audio_bytes))

    except FileNotFoundError as e:
        main_logger.error("Audio file not found: %s", e)
        sys.exit(1)
    except PermissionError as e:
        main_logger.error("Permission denied while reading audio file: %s", e)
        sys.exit(1)
    except ValueError as e:
        main_logger.error("Invalid audio input: %s", e)
        sys.exit(1)
    except TypeError as e:
        main_logger.error("Audio source type error: %s", e)
        sys.exit(1)
    except OSError as e:
        main_logger.error("OS error while reading audio source: %s", e)
        sys.exit(1)
    except Exception:
        main_logger.exception("Unexpected error while loading audio source.")
        sys.exit(1)

    # load audio meta data json
    audio_json_path =args.audio_wav_path.replace(".wav", ".json")
    try:
        call_data = load_call_json(audio_json_path)
        main_logger.info("Loaded <<Call>> <<Metadata>> successfully.")

    except FileNotFoundError:
        main_logger.warning("<<Call>> <<Metadata>> file %s not found.", audio_json_path)
        sys.exit(1)
    except PermissionError as e:
        main_logger.error("Permission denied reading <<Call>> <<Metadata>> %s: %s", audio_json_path, e)
        sys.exit(1)
    except json.JSONDecodeError as e:
        main_logger.error(
            "<<Call>> <<Metadata>> file %s is not valid JSON (line %s col %s): %s",
            audio_json_path, e.lineno, e.colno, e.msg
        )
        sys.exit(1)
    except UnicodeDecodeError as e:
        main_logger.error("Encoding error reading <<Call>> <<Metadata>> %s: %s", audio_json_path, e)
        sys.exit(1)
    except ValueError as e:
        main_logger.error("Invalid <<Call>> <<Metadata>> in %s: %s", audio_json_path, e)
        sys.exit(1)
    except OSError as e:
        main_logger.error("OS error while loading <<Call>> <<Metadata>> %s: %s", audio_json_path, e)
        sys.exit(1)
    except Exception:
        main_logger.exception("Unexpected <<Error>> while loading <<Call>> <<Metadata>> %s", audio_json_path)
        sys.exit(1)

    short_name = args.system_short_name
    talkgroup_decimal = call_data.get("talkgroup", 0)

    if not short_name:
        main_logger.error("<<System>> <<Short <<Name>> not in call metadata. Cannot Process")
        sys.exit(1)

    # get system config
    system_config = config_data.get("systems", {}).get(short_name, {})
    if not system_config:
        main_logger.error("<<System>> <<configuration>> not in config data. Cannot Process")
        sys.exit(1)

    # get talkgroup config
    talkgroup_config = get_talkgroup_config(system_config.get("talkgroup_config", {}), call_data)
    if not talkgroup_config:
        main_logger.error("<<Talkgroup>> <<configuration>> not in config data. Cannot Process")
        sys.exit(1)


    # transcribe
    if system_config.get("transcribe", {}).get("enabled", 0) == 1:
        if talkgroup_decimal not in system_config.get("transcribe", {}).get("allowed_talkgroups", []) and "*" not in system_config.get("transcribe", {}).get("allowed_talkgroups", []):
            main_logger.debug(
                f"<<Transcribe>> <<Disabled>> for Talkgroup {call_data.get('talkgroup_tag') or call_data.get('talkgroup')}")
        else:
            transcribe_result = transcribe_audio_bytes(audio_bytes, base_url=system_config.get("transcribe", {}).get("api_url"), api_key=system_config.get("transcribe", {}).get("api_key"),model=system_config.get("transcribe", {}).get("model"))
            call_data["transcript"] = transcribe_result
            main_logger.debug(call_data.get("transcript"))

    # send to discord
    if talkgroup_config.get("discord_webhook_url"):
        try:
            post_call_to_discord(
                webhook_url=talkgroup_config["discord_webhook_url"],
                call_data=call_data,
                audio_bytes=audio_bytes,
                talkgroup_config=talkgroup_config,
                timezone_name=DEFAULT_TIMEZONE,
                username="Scanner Bot",
                filename=os.path.basename(args.audio_wav_path) if args.audio_wav_path else "call.wav",
            )
            main_logger.info("Posted call to Discord successfully.")
        except Exception as e:
            main_logger.error("Failed posting to Discord: %s", e)
    else:
        main_logger.debug("No discord_webhook_url configured for this talkgroup.")




