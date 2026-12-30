---
title: 'How to let a sandbox push only some files to GitHub'
description: 'My Claude Code sessions read the web, so I don''t want them to write to GitHub. Here is git-relay, a small Git remote in Go that sits in front of GitHub and lets only some files reach main.'
date: '2026-12-30'
draft: true
habitat: [Git, Go, Security]
latin: 'Ianitor severus'
style: branch
---

At home, I have Claude Code sessions that run in a container, on a private repository. They read the web, so a page can trick them into running something I didn't ask for. Still, I want them to commit what they write all day: notes, guides, some data. But not code.

So I need a remote that takes a push only when it touches some files.

## Doesn't GitHub do that?

It does, with [push rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets#push-rulesets). One of [the rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#restrict-file-paths) is "Restrict file paths": it blocks the commits that change the paths you list.

Unfortunately, [push rules are for private repositories on a GitHub Team plan](https://github.blog/changelog/2024-09-10-push-rules-are-now-generally-available-and-updates-to-custom-properties/), and for internal ones on GitHub Enterprise. My repository is private, on my personal account. So it's not for me.

{{< note >}}GitHub Team is a plan for organizations, paid per user.{{< /note >}}

And I'm not sure it would fit anyway. A push ruleset applies to every push to the repository, mine included, unless I'm on its bypass list. And this list takes roles, teams and GitHub Apps. I didn't find a way to say "this token only".

## So I wrote a relay

The sessions have no write access to GitHub at all. Their `origin` is git-relay, a small HTTP server in another container. It's the only one that has a GitHub token:

![Three boxes: the sandbox, git-relay and GitHub. The sandbox pushes to git-relay. git-relay pushes main to GitHub when every file is allowed, and the other branches wait in the relay. The GitHub token, circled, is in the relay only: the sandbox has no token, and no way to change the checks](relay.svg)

A session that got tricked can't read the token, and it can't change the checks either: they are not in its container.

{{< note >}}Why HTTP? The sandbox of Claude Code lets nothing else out.{{< /note >}}

The relay is one Go binary, with three roles. Here is a simplified version of its `main()`:

```go {title="main.go"}
func main() {
	// The hook is a link to this program.
	if filepath.Base(os.Args[0]) == "pre-receive" {
		if err := preReceive(os.Stdin, os.Stdout); err != nil {
			os.Exit(1)
		}

		return
	}
	// The credential helper of Git.
	if len(os.Args) == 3 && os.Args[1] == "credential" {
		if os.Args[2] == "get" {
			fmt.Printf("username=x-access-token\npassword=%s\n", os.Getenv("GITHUB_TOKEN"))
		}

		return
	}

	server := &http.Server{Addr: ":8080", Handler: newRelay(repository), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(server.ListenAndServe())
}
```

So it's the server, the `pre-receive` hook of its own repository, and the program Git asks for a password when it talks to GitHub. The configuration of Git, in the image, plugs the last two:

```ini {title="/etc/gitconfig"}
[core]
	hooksPath = /usr/local/lib/git-relay/hooks
[credential "https://github.com"]
	helper = /usr/local/bin/git-relay credential
[http]
	# Without a login: only the containers of the sessions reach the relay.
	receivepack = true
```

In `hooksPath`, there is one file: `pre-receive`, a symbolic link to the binary.

## Who speaks Git?

Not me 😅 Git ships a CGI program that serves a repository over HTTP, `git-http-backend`. And Go has a CGI handler in its standard library. So the relay gives every request to Git:

```go {title="relay.go"}
func newGitBackend(projectRoot string) http.Handler {
	backend := &cgi.Handler{
		Path: gitExecPath() + "/git-http-backend",
		Env:  []string{"GIT_HTTP_EXPORT_ALL=1", "GIT_PROJECT_ROOT=" + projectRoot},
		// GITHUB_TOKEN: for the hook, which pushes to GitHub.
		InheritEnv: []string{"GITHUB_TOKEN", "HOME", "PATH"},
		Stderr:     log.Writer(),
	}

	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		// Git sends a large push in chunks, which the CGI handler refuses: without a length,
		// git-http-backend reads until the end.
		r.TransferEncoding = nil
		backend.ServeHTTP(w, r)
	})
}
```

Have you noticed `r.TransferEncoding = nil`? Git sends a large push with a chunked body, and `net/http/cgi` answers 400 to those. So a small push goes through, and a large one doesn't. There is a test with a large file now.

## What happens on a fetch?

A fetch starts with a request to `/info/refs?service=git-upload-pack`. When the relay sees it, it first fetches `main` and `db` from GitHub, under a lock, because sessions start together. Then it lets Git answer.

{{< note >}}`db` is a branch that only holds data.{{< /note >}}

If GitHub doesn't answer, the fetch fails. I prefer that to a session that works on an old `main` without knowing it.

## What happens on a push?

The hook receives the list of the branches to update. For `main` and `db`, it refuses:

- A deletion
- A push that doesn't start from the last commit of GitHub
- A merge commit, because a merge could hide a change from the next check
- A commit that changes a file that is not allowed

The last check reads every new commit, not only the last state:

```go {title="prereceive.go"}
// findRefusedFiles checks each commit, not only the last state: what a commit adds and the next one
// removes would stay in the history.
func findRefusedFiles(ref, newCommits string) ([]string, error) {
	commits, err := git("rev-list", "--reverse", newCommits)
	if err != nil {
		return nil, err
	}
	var refused []string
	for _, commit := range strings.Fields(commits) {
		// -z: without it, Git quotes the paths with an accent, which would match nothing.
		paths, err := git("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", commit)
		if err != nil {
			return nil, err
		}
		for path := range strings.SplitSeq(paths, "\x00") {
			if path != "" && !isAllowed(ref, path) {
				refused = append(refused, fmt.Sprintf("%.7s %q", commit, path))
			}
		}
	}

	return refused, nil
}
```

And here is the list of what is allowed:

```go {title="prereceive.go"}
func isAllowed(ref, path string) bool {
	isMarkdown := strings.HasSuffix(path, ".md")
	if ref == "refs/heads/db" {
		return isMarkdown || strings.HasSuffix(path, ".csv")
	}
	if strings.HasPrefix(path, ".claude/") {
		// The skills and the settings of Claude run on my laptop.
		return strings.HasPrefix(path, ".claude/memory/")
	}
	if isMarkdown || strings.HasPrefix(path, "guide/") {
		return true
	}
	project, _, isResource := strings.Cut(path, "/resources/")

	return isResource && !strings.Contains(project, "/")
}
```

A Markdown file is fine, except in `.claude/`: a skill is a Markdown file too, and Claude follows it on my laptop.

One refused file, and the whole push is refused, with the list of the files. Otherwise, the hook pushes to GitHub itself. If GitHub says no, the hook fails, so the relay doesn't move its own branch either.

## And the code?

A session can still push code, on another branch. The relay takes it, and keeps it: it never goes to GitHub.

Then I fetch it from my laptop. The relay publishes no port and has no SSH server, so Git goes through `docker exec`:

```bash
git -c protocol.ext.allow=always fetch 'ext::ssh my-server docker exec -i git-relay %S /var/lib/git-relay/my-repo.git' '+refs/heads/*:refs/remotes/relay/*'
```

{{< note >}}`ext::` runs any command as a Git transport. `%S` becomes `git-upload-pack`.{{< /note >}}

I read the branch, and I merge it myself, with my signature.

## Why a hook, and not a check in the HTTP server?

Because a push arrives as a pack, a binary file. To know which files it changes, you have to unpack it. And Git already does that: it unpacks the push in a quarantine directory, runs `pre-receive`, and only then updates the branches. The hook sits exactly where I need it. Without it, I would have to write a part of `git receive-pack` again.

The quarantine got me in the tests, though. My first fake GitHub was a local repository, and the push from the hook failed:

```
ref updates forbidden inside quarantine environment
```

With a path, Git runs the other side of the push in the environment of the hook. So in the tests, the fake GitHub is a second HTTP server, and a `url.insteadOf` in the configuration of Git sends the real URL to it.

## The container

Since the relay holds the token, its container gets as little as possible. Here is its service, in Docker Compose:

```yaml {title="compose.yaml"}
git-relay:
    image: git-relay
    cap_drop: [ALL]
    env_file: git-relay.env
    init: true
    read_only: true
    security_opt:
        - no-new-privileges:true
    tmpfs:
        - /tmp
    volumes:
        - git-relay:/var/lib/git-relay
```

No capabilities, a read-only file system, and no published port: only the containers next to it can talk to it. The image is Alpine with Git and the binary, and weighs 44 MB.

## Does it work?

The first version was a shell script behind lighttpd. I rewrote it in Go, with tests, and that's the version of this article.

With it, in the real container, I tried:

- A fetch
- A push of code to `main`, which is refused
- A push of code to another branch, that I fetched from my laptop
- The token, with a `git push --dry-run` to GitHub

But I have not seen an allowed push go all the way to `main` on GitHub yet, outside the tests.

## Conclusion

The relay limits the damage. It doesn't remove it: a session that got tricked can still do what is allowed, like pushing a wrong text in a guide. But it can't touch the code, and it can't leak a token it never had.
