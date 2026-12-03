# PR de démonstration (soutenance)

Cette PR ne sert qu'à montrer le parcours d'une modification pendant la soutenance. Elle ne change ni le code ni le pipeline, et sera fermée sans fusion.

Ce qu'elle montre :

1. Les checks requis partent sur la PR : Lint, Tests 3.11 et 3.12, Secrets, bandit, sca, image, plus Semgrep et `Gouvernance (R2)`.
2. La fusion est bloquée tant que deux relecteurs distincts de l'auteur n'ont pas approuvé (ruleset `main`).
3. Un nouveau push annule les approbations déjà données (`dismiss_stale_reviews_on_push`), et le dernier push doit être approuvé par quelqu'un d'autre que son auteur (`require_last_push_approval`).
