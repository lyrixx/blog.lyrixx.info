---
title: 'Nativella turns any PHP application into a desktop or mobile app'
description: 'Nativella runs a Symfony, Laravel or plain PHP application in a native window, on a computer or on a phone. PHP lives inside the app, behind the webview of the system, with no web server and no Electron.'
date: '2026-12-15'
habitat: [PHP, Rust, Tauri]
latin: 'Elephas fenestratus'
style: algae
---

[Nativella](https://nativella.dev/) runs your PHP web application as a desktop app. Your Symfony, Laravel or plain PHP project opens in a native window, with menus, dialogs, notifications and a tray icon. The same project also builds into an Android or an iOS app, experimentally. **PHP runs inside the app itself**, so there is no web server, and no port to open. And there is no Electron either.

![The Notes demo in a window on Ubuntu, titled after the open note, with its File, Edit, View, Window and Help menus. The list of notes is on the left, and the note Launch checklist, written in Markdown, is on the right, with its Edit, Copy, Export… and Delete buttons](notes.jpg)

## Why another one?

When I saw [NativePHP](https://nativephp.com/), I found the idea really cool. You write a PHP application, and you get a desktop app. But it **only works with Laravel**. Too bad!

Not long ago, I saw a talk about it. And again, the strong coupling to Laravel bothered me. I wanted something that **works with any framework, or with none**.

So I looked at how to fix that in NativePHP. But the coupling was too strong.

And I did not like the overall design either. On a computer, NativePHP runs on [Electron](https://www.electronjs.org/), which ships Chromium and Node.js with each application. Pages render the same everywhere. But every app carries a whole browser, so it's heavy.

{{< note >}}The Electron executable alone weighs 194 MB.{{< /note >}}

I know [Tauri](https://tauri.app/), a Rust framework for desktop apps. Instead of shipping a browser, it **uses the webview of the system**: the browser engine the OS already has, WebKitGTK on Linux, WKWebView on macOS and WebView2 on Windows. I know [static-php-cli](https://github.com/crazywhalecc/static-php-cli), which builds PHP as a static binary, so it runs on a machine without PHP. And I have a bit of experience with PHP embedded in another program, with [php-wasm-builder](/posts/php-wasm-builder-1-0-is-out/) and [FrankenPHP](https://frankenphp.dev/), a web server written in Go with PHP inside.

So I wondered if I could put them together, and get something light and fast, that works with any framework.

That's how Nativella was born. Its [first commit](https://github.com/lyrixx/nativella/tree/850aa2df4b9f15c680b81ca07696914744565496), on 2026-10-10, is a proof of concept: can a Tauri window hand its requests to PHP, without an HTTP server? It can, and a Symfony page with Twig and a session took **about 5 ms**. 0.1.0 came out two days later, and 0.8.0 on 2026-12-14.

## What can it do?

Nativella needs a `public/index.php`, **and nothing else**. Here is a whole application:

```php {title="public/index.php"}
<?php

$name = htmlspecialchars($_GET['name'] ?? 'world');
?>
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Hello</title>
<h1>Hello, <?= $name ?>!</h1>
<form>
    <input name="name" placeholder="Your name" autofocus>
    <button>Greet me</button>
</form>
```

Then you run it, with the `nativella` command. It carries its own PHP, and the [releases](https://github.com/lyrixx/nativella/releases) have it for Linux and macOS:

```bash
nativella run .
```

A window opens on the page. Submit the form, and `$_GET` is filled, as behind any web server. But no server started: **`ss -ltnp` shows no new port**.

{{< note >}}Nothing listens on `127.0.0.1`, so no other program on the machine can reach the app.{{< /note >}}

Your Symfony or Laravel application opens the same way. **The front controller is untouched**, and `$_SERVER`, `$_POST`, cookies, sessions and `header()` work as usual. And when you save a file, the window reloads with the new code.

The repository has three demos: Notes with Symfony, Tasks with Laravel, and Snippets in plain PHP. Here is Tasks, on macOS:

![The Tasks demo, a Laravel application, in a macOS window: four open tasks and three done](laravel-tasks-macos.jpg)

A window is a good start. But a desktop app also wants native things: a menu, a dialog, a notification. That's the job of the PHP package:

```bash
composer require nativella/nativella
```

Native features are PHP objects:

```php
use Nativella\Nativella;

$native = Nativella::create();

$native->window->setTitle('3 unsaved notes');
$native->notification->send('Export finished', 'notes.zip is in your Downloads.');
```

With Symfony, [the bundle](https://nativella.dev/docs/symfony/) registers each of them as a service. So a controller can ask the user before deleting a note:

```php {title="src/Controller/NoteController.php"}
use Nativella\Dialog;
use Nativella\Dialog\MessageKind;
use Symfony\Component\HttpFoundation\RedirectResponse;
use Symfony\Component\Routing\Attribute\Route;
use Symfony\Component\Security\Http\Attribute\IsCsrfTokenValid;

#[Route('/notes/{id}/delete', methods: ['POST'])]
#[IsCsrfTokenValid('delete-note')]
public function delete(Note $note, Dialog $dialog): RedirectResponse
{
    if ($dialog->confirm(\sprintf('Delete "%s"?', $note->getTitle()), kind: MessageKind::Warning, okLabel: 'Delete')) {
        $this->notes->remove($note);
        $this->entityManager->flush();
    }

    return $this->redirectToRoute('note_index', status: 303);
}
```

Have you noticed that `confirm()` returns a boolean? **PHP waits for the click, then carries on.** There is no callback to write, and no JavaScript. On macOS, the dialog is a sheet attached to the window:

![A confirmation sheet attached to the window of the Notes demo on macOS, titled Delete the note, with Cancel and Delete buttons](dialogs-confirm-macos.jpg)

It works the other way too. A menu item clicked, files dropped on a window, a global shortcut pressed: each comes back to PHP as a typed event. The context menu of a note, for instance, is set by PHP, and each click comes back as a `MenuItemClicked`:

![The context menu of a note in the Notes demo on macOS, with Open, Edit, Pin to the top, Duplicate, Export… and Delete…](menus-context-macos.jpg)

With Symfony, it's a regular listener. Here is the one from Notes, a bit shortened, that imports the files dropped on its window:

```php {title="src/EventListener/DroppedFilesListener.php"}
use Nativella\Event\WindowFilesDropped;
use Nativella\Notification;

#[AsEventListener]
final readonly class DroppedFilesListener
{
    public function __construct(
        private EntityManagerInterface $entityManager,
        private NoteImporter $importer,
        private Notification $notification,
    ) {
    }

    public function __invoke(WindowFilesDropped $event): void
    {
        $result = $this->importer->import($event->paths);
        $this->notification->send('Nativella Notes', $result->summary());

        $this->entityManager->flush();
    }
}
```

There are APIs for windows, application and context menus, the tray icon, dialogs, notifications, the clipboard, global shortcuts, settings, secrets, timers, child processes, and a few more. [What runs where](https://nativella.dev/docs/platforms/) lists them all.

And the data? A desktop app has no database server. Each app gets its own data directory, and the Symfony and Laravel integrations keep **an SQLite database** there. They migrate it when the app starts.

{{< note >}}So each user has their own database, and the app works offline.{{< /note >}}

## How do I give it to my users?

Your users don't have PHP, and they don't want to install it. So `nativella build` writes **one executable, with your project and PHP inside**:

```bash
nativella build
```

It prepares a copy of your project for production first. Composer installs the dependencies again, without the dev ones, and Symfony or Laravel get their production environment. Your working copy is left alone, and only needs Composer on the machine.

The executable lands in `dist/`. On Linux, it only needs the webview, WebKitGTK, and the desktops of Ubuntu, Debian with GNOME and Fedora already have it. On a Mac, `nativella build` makes an app instead. There are Debian packages too, and the executables can update themselves.

The executable of the Symfony demo weighs 95 MB in the last release. Nearly all of it is PHP and its libraries, with the data of every language for intl (36 MB). The project only adds 4 or 5 MB, `vendor/` included.

So, is it lighter than NativePHP? The [comparison page](https://nativella.dev/docs/comparison/) measured both on the same new Laravel 13 project, on Linux, with Nativella 0.5 and NativePHP Desktop 2.4. The Debian package weighs **36 MB against 113 MB**, and the running app takes **255 MB of memory against 405 MB**. WebKitGTK is not in the package, as the system has it, but its processes are counted in the memory. Take these numbers as orders of magnitude, from one light page on one machine.

NativePHP is the mature one, though. For an app that must ship on Windows, as a notarized macOS app, or in the stores, it's the one to pick today.

## And on a phone?

Experimentally, the same project builds into an Android APK and an iOS app, **without Android Studio, Xcode or a Mac**. `nativella android` downloads the template APK of its release, once, and adds your project to it. With `--qr`, it then serves the APK on your local network, behind a QR code printed in the terminal. The phone scans it and installs the app, without a cable:

```bash
nativella android . --qr
```

`nativella ios` does the same with the template app of iOS, for the simulator, or for an iPhone with your Apple certificate and provisioning profile.

![The Notes demo in the iOS simulator: the list of notes with the Launch checklist note open, then the native confirmation to delete it](mobile-ios.jpg)

Apps have run on **a real Android phone and on an iPhone**. And the CI opens the Symfony demo in an Android emulator and in the iOS simulator, at each change that can break it.

Phones get APIs of their own: haptics, geolocation, biometrics, a barcode scanner, NFC tags and the share sheet. Here, iOS asks for the location, and PHP gets the position:

![The Notes demo in the iOS simulator: iOS asks whether Nativella Notes may use the location, then the note shows the position PHP received, as a link](phone-apis-location-ios.jpg)

## How does it work?

Nativella has three parts: a shell written in Rust, on top of Tauri, a runtime that runs PHP, and the PHP package.

Let's follow a request. The window loads `php://localhost/`. `php` is a custom URI scheme: an address like `http://`, but the shell registers it with Tauri. So the webview hands these requests to Rust, instead of sending them to the network.

Rust looks at the path first. A file of `public/`, like a stylesheet or an image, is read from disk and sent back right away. Everything else goes to PHP.

PHP lives on its own thread, in the same process. It starts once, with the app, then serves the requests one at a time. But PHP needs a way in. It talks to the outside world through a SAPI, its Server API: `cli` when you run `php` in your terminal, `fpm` behind nginx. Nativella has its own, written in Rust with [ext-php-rs](https://github.com/davidcole1340/ext-php-rs), a library that binds Rust to the C API of PHP. For each request, it does what PHP-FPM does: it fills `$_SERVER`, hands the body to PHP, runs `public/index.php`, and collects the output, the status code and the headers. **The front controller can't tell the difference.**

Here is the whole path:

![The webview asks for php://localhost/. In the application's process, Rust reads the files of public/ from disk, and hands the other requests to the PHP thread, where the custom SAPI runs index.php. Between Rust and PHP, everything stays in memory, with no port](request.svg)

Then the response goes back to the webview. There is no HTTP and no port: **the request never goes through the network**.

{{< note >}}A web server, without the server.{{< /note >}}

The native APIs go the other way. The runtime registers one function in PHP:

```php
$answer = nativella_call('window.setTitle', '{"title": "3 unsaved notes"}'); // '{"result":{}}'
```

JSON in, JSON out. The PHP package is a thin layer of classes over this function. The call runs on the PHP thread, while the main thread keeps the windows alive. That's how `confirm()` can wait for the user: **PHP blocks, the window does not.**

And the events? They come in as requests. The shell sends a `POST /_nativella/event` with the event in JSON, and the runtime marks it with `$_SERVER['NATIVELLA_INTERNAL']`. A page can't set a server variable, as its headers only become `HTTP_*` variables. So this check is enough to keep the endpoint private.

## What broke?

Serving an application on a custom scheme mostly works. But the proof of concept found a few gaps in WebKitGTK, the webview on Linux. It neither stores the cookies a response sets nor sends them back, so each request started a new session. Not great for a login form. And it follows no redirect: the page got the raw `302`.

So the runtime does it. It keeps a cookie jar, and it follows the redirects itself. For a navigation, it answers a tiny page that runs `location.replace()`, so the address and the history end up where a real redirect would put them.

{{< note >}}A `fetch()` gets the target directly, but sees `redirected: false`. Turbo, the JavaScript library of Hotwire, does not like that.{{< /note >}}

PHP had a surprise too. `sapi_activate()` sets every request to HTTP/1.0, whatever the SAPI says. With HTTP/1.0, `header('Location: …')` answers a `DELETE` with a `302`, which the runtime would follow with… **another `DELETE`**. With HTTP/1.1, it's a `303`, followed with a `GET`, as under PHP-FPM. So the runtime sets HTTP/1.1 back, right after.

Last one: frameworks build absolute URLs as `http://localhost/…`, because that's what the SAPI tells them. And nothing listens there! So the runtime rewrites them to `php://localhost/…` in the HTML and the CSS that PHP answers.

## And the executable?

`nativella build` appends your project to a copy of the `nativella` executable itself:

```text
[executable][project .tar.gz][manifest JSON][archive length][manifest length][NTVLLA01]
```

At startup, the executable looks for this trailer. When it finds one, it runs the embedded project instead of reading its command line, and extracts it once in the user's cache directory. PHP is already there: static-php-cli builds it as a static library, which is linked into the executable.

## What does not work?

Nativella is young, and experimental. I develop it on Linux. The demos and the native APIs were tried on a Mac, but the apps are not notarized, so macOS warns on their first launch. Windows is untested.

There is one PHP thread. So **a slow request holds back every window**, and so does an open dialog. And there is no worker mode yet: Symfony boots at each request, as under PHP-FPM, which takes about 3 ms. Worker mode and several PHP threads are next on the [roadmap](https://nativella.dev/docs/limitations/#roadmap).

Responses are not streamed either. A streamed response arrives whole, and server-sent events arrive all at once, at the end. [Limitations and roadmap](https://nativella.dev/docs/limitations/) lists the rest. Read it before you start.

## Conclusion

I really enjoyed exploring these topics. It led me to open a few small pull requests here and there, on topics I didn't know well, like [this fix in wry](https://github.com/tauri-apps/wry/pull/1911), the webview library of Tauri. So I learned new things along the way, like window managers or ext-php-rs.

I talked about Nativella with a few people, and they liked it too. So I'm a bit excited, I must admit 😁

Thanks to the people behind Tauri, static-php-cli and ext-php-rs, which Nativella stands on. And thanks to NativePHP, for the idea.

The [documentation](https://nativella.dev/docs/) has everything else, starting with [Getting started](https://nativella.dev/docs/getting-started/), from an empty directory to a desktop app. The code is [on GitHub](https://github.com/lyrixx/nativella), under the MIT license.

So try it on an application you already have. If it does not work, [open an issue](https://github.com/lyrixx/nativella/issues). I can't wait to see where it goes!
