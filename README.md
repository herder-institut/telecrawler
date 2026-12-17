# telecrawler

A command-line tool for crawling Telegram channels based on user-defined keywords.

## Highlights

- Easy-to-use command-line interface (CLI)
- Crawl Telegram channels based on keywords
- Include linked Telegram channels and source channels of forwarded messages
- Export results to JSON
- Resume interrupted or previously started crawls

## Overview

This CLI software was developed as part of a university project by students of the Master’s programme **Cultural Data Studies** at the [**Marburg Centre for Digital Culture and Infrastructure (MCDCI)**](https://www.uni-marburg.de/de/mcdci), Philipps University Marburg, in cooperation with the [**Herder Institute for Historical Research on East Central Europe – Institute of the Leibniz Association**](https://www.herder-institut.de/).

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

You can install `telecrawler` using `pipx`:

``` bash
pipx install git+https://github.com/herder-institut/telecrawler.git
```

If `pipx` is not installed on your system yet, please follow the official installation guide: <https://pipx.pypa.io/stable/how-to/install-pipx/>

## Development

To install the package locally for development, clone the repository and install it in editable mode:

``` bash
git clone https://github.com/herder-institut/telecrawler.git
cd telecrawler
python -m venv .venv
source .venv/bin/activate # on Windows: .venv\Scripts\activate
pip install -e .
```

> If you have SSH set up with GitHub, you can clone via
> `git clone git@github.com:herder-institut/telecrawler.git` instead.

Alternatively, you can use [uv](https://docs.astral.sh/uv/) to handle the virtual environment and dependencies:

``` bash
git clone https://github.com/herder-institut/telecrawler.git
cd telecrawler
uv sync
```

`uv sync` creates a virtual environment (`.venv`), installs all dependencies at the exact versions pinned in `uv.lock`, and installs `telecrawler` in editable mode.

> Note: For the 'Development' installation, the `telecrawler` command is only available inside the virtual environment.
> In each new terminal, the virtual environment needs to be activated first with `source .venv/bin/activate`
> (on Windows: `.venv\Scripts\activate`), or, when using uv, prefix commands with `uv run` instead (e.g. `uv run telecrawler --version`).

## Usage

The Telegram Crawler provides a command-line interface with several commands and subcommands.

### `telecrawler --version`

Show the currently installed version of the crawler.

``` bash
telecrawler --version
```

### `telecrawler --help`

Show the available commands and options.

``` bash
telecrawler --help
```

Please note that the CLI uses subcommands. To see the available options for a specific subcommand, use `--help` after the subcommand. Example:

``` bash
telecrawler config --help
```

### Configuration

The `config` command is used to view and modify the current configuration.

``` bash
telecrawler config COMMAND
```

#### API configuration

##### Get API configuration

Display the current Telegram API configuration, such as the API ID.

``` bash
telecrawler config get api
```

###### Set API configuration

Configure the Telegram API settings, such as the API ID and API hash.

``` bash
telecrawler config set api
```

> Hint: To get your API ID and hash,
>
> 1.  log in to your Telegram account you want to use for this purpose at <https://my.telegram.org/>.
> 2.  Click under API Development tools.
> 3.  A *Create new application* window will appear. Fill in your application details. There is no need to enter any *URL*, and only the first two fields (*App title* and *Short name*) can currently be changed later.
> 4.  Click on *Create application* at the end. Remember that your **API hash is secret** and Telegram won’t let you revoke it. Don’t post it anywhere!
>
> Source: <https://docs.telethon.dev/en/stable/basic/signing-in.html>

##### Crawler configuration

###### Get crawler configuration

Display the current crawler configuration, such as configured channels and keywords.

``` bash
telecrawler config get crawler
```

###### Set API configuration

Configure the crawler settings, such as the list of channels and keywords.

``` bash
telecrawler config set crawler
```

The API and crawler settings are configured through an interactive command-line prompt. Channel and keyword lists can be entered as comma-separated, semicolon-separated, or space-separated lists. Example:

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

### Log in and log out

Before crawling Telegram channels, you neet to log in to the Telegram account associated with your API ID and API hash.

After setting up the configuration, start a new Telegram session by running:

``` bash
telecrawler login
```

This creates a `.session` file.

> *Note: You only need to log in once per installation. If you have already logged in before and the `.session` file still exists, you do not need to run the `login` command again.*

If you want to log out of the current Telegram session and delete the `.session` file, use:

``` bash
telecrawler logout
```

### `telecrawler crawl`

To crawl Telegram channels using the current configuration, run:

``` bash
telecrawler crawl
```

By default, this creates a new folder in your system’s `Downloads` directory. The folder is named according to the following pattern: `crawling-results_YYYY-MM-DD`.

`YYYY-MM-DD` represents the current date in year-month-day format, for example: `crawling-results_2026-06-30`.

The crawling results are saved in this folder. To specify a custom output folder, use the `--path` option:

``` bash
telecrawler crawl --path YOUR-PATH
```

or the short option

``` bash
telecrawler crawl -p YOUR-PATH
```

Please note that `YOUR-PATH` must be a valid path on your computer. You should include the final directory name in the path. Examples:

``` bash
telecrawler crawl --path ~/Documents/my-crawl_2026-06-30
```

On Windows:

``` bash
telecrawler crawl --path "C:\Users\YourName\Documents\my-crawl_2026-06-30"
```

#### Crawling Depth

You can set the crawling depth to control how far the crawler follows related channels through Telegram links and forwarded messages. The default value is `2`.

Depth `1` crawls only the configured input channels, which you can get using `telecrawler config get crawler`. Depth `2` also crawls channels detected in the first depth level, for example through Telegram links or forwarded messages.

To set the crawling depth, use:

``` bash
telecrawler crawl --depth 3
```

or

``` bash
telecrawler crawl -d 3
```

Please note that the argument must be an integer type.

> *Note: If a crawl is interrupted, the crawler automatically esumes from the latest checkpoint. A checkpoint is created after each successfully crawled channel.*

## Disclaimer

This software is intended for academic and research purposes. Users are responsible for complying with Telegram’s Terms of Service, applicable data protection regulations, and ethical research standards.