# Telegram-Crawler

A command-line tool for crawling Telegram channels based on user-defined keywords.

## Highlights

- Easy-to-use command-line interface (CLI)
- Crawl Telegram channels based on keywords *(currently in progress)*
- Include linked Telegram channels and source channels of forwarded messages *(currently in progress)*
- Export results to JSON and CSV *(currently in progress)*

## Overview

This CLI software was developed as part of a university project by students of the Master’s programme **Cultural Data Studies** at the **Marburg Centre for Digital Culture and Infrastructure (MCDCI)**, Philipps University Marburg, in cooperation with the **Herder Institute for Historical Research on East Central Europe – Institute of the Leibniz Association**.

The tool is designed to support data collection from Telegram channels for research purposes, for example in the context of content analysis, discourse analysis, or social network analysis.

### Functionality

The software takes a set of Telegram channels and a set of search keywords as input.

For each channel, the program searches all messages for the specified keywords. Messages containing at least one keyword are saved. In addition, the crawler can continue by following:

- Telegram channels linked in messages
- Source channels of forwarded messages

This allows users to collect relevant Telegram data and explore relationships between channels.

### Authors

- Johannes-Andreas Becker
- Isabel Kreuder
- Jakob Krueger

## Installation

Using `pipx`

```bash     
pipx install
```

## Development

To install the package locally for development, clone the repository and install it in editable mode:

```bash
git clone <repository-url>
cd <repository-name>       
pip install -e .
```

## Usage

The Telegram Crawler provides a command-line interface with several commands and subcommands.

### `telegram-crawler --version`

Show the currently installed version of the crawler.

```bash
telegram-crawler --version
```

### `telegram-crawler --help`

Show the available commands and options.

```bash
telegram-crawler --help
```

Please note that the CLI uses subcommands. To see the available options for a specific subcommand, use `--help` after the subcommand.
Example:

```bash
telegram-crawler config --help
```

### Configuration

The `config` command is used to view and modify the current configuration.

```bash
telegram-crawler config COMMAND
```

#### API configuration

##### Show API configuration

Display the current Telegram API configuration, such as the API ID.

```bash
telegram-crawler config show api
```

###### Edit API configuration

Configure the Telegram API settings, such as the API ID and API hash.

```bash
telegram-crawler config edit api
```

##### Crawler configuration

###### Show crawler configuration

Display the current crawler configuration, such as configured channels and keywords.

```bash
telegram-crawler config show crawler
```

###### Edit API configuration

Configure the crawler settings, such as the list of channels and keywords.

```bash
telegram-crawler config edit crawler
```

The API and crawler settings are configured through an interactive command-line prompt.
Channel and keyword lists can be entered as comma-separated, semicolon-separated, or space-separated lists.
Example:

```
channel1, channel2, channel3
```

or:

```
channel1; channel2; channel3
```

or:

```
channel1 channel2 channel3
```

or:

```
channel1; channel2, channel3 channel4
```

## Disclaimer

This software is intended for academic and research purposes. Users are responsible for complying with Telegram’s Terms of Service, applicable data protection regulations, and ethical research standards.
